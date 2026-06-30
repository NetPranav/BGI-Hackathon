import logging
import threading
import time
import subprocess
import multiprocessing as mp
import numpy as np
import cv2
from queue import Empty, Full

from backend.config.settings import settings
from backend.streaming.frame_buffer import FrameBuffer
from backend.world_model.core import WorldModel

logger = logging.getLogger(__name__)


class VideoIngestionProcess(mp.Process):
    """
    Runs cv2.VideoCapture / GStreamer in a separate process to avoid Python GIL
    blocking the main AI event loop. Pushes decoded frames to a multiprocessing Queue.
    """
    def __init__(self, source: str, frame_queue: mp.Queue, command_queue: mp.Queue):
        super().__init__(daemon=True, name="VideoIngestionProcess")
        self.source = source
        self.frame_queue = frame_queue
        self.command_queue = command_queue

    def run(self):
        cap = None
        process = None
        gstreamer_width, gstreamer_height = 1280, 720
        gstreamer_frame_size = gstreamer_width * gstreamer_height * 3

        if self.source.startswith("gstreamer:"):
            port = int(self.source.split(":")[1])
            gst_cmd = [
                "gst-launch-1.0", "-q",
                "udpsrc", f"port={port}",
                "!", "application/x-rtp,media=video,encoding-name=H264,payload=96",
                "!", "rtph264depay", "!", "h264parse", "!", "avdec_h264",
                "!", "videoscale", "!", f"video/x-raw,width={gstreamer_width},height={gstreamer_height}",
                "!", "videoconvert", "!", "video/x-raw,format=BGR",
                "!", "fdsink", "sync=false"
            ]
            try:
                # On Windows, setting shell=True helps resolve executables in PATH
                import os
                use_shell = os.name == 'nt'
                # If shell=True, we should pass the command as a single string
                if use_shell:
                    gst_cmd = " ".join(gst_cmd)
                process = subprocess.Popen(gst_cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, shell=use_shell)
            except FileNotFoundError:
                logger.error("GStreamer executable 'gst-launch-1.0' not found in PATH.")
                return
        else:
            cap = cv2.VideoCapture(self.source)

        while True:
            # Check for commands
            try:
                cmd = self.command_queue.get_nowait()
                if cmd == "STOP":
                    break
            except Empty:
                pass

            ret = False
            frame = None
            if process:
                raw_frame = process.stdout.read(gstreamer_frame_size)
                if raw_frame and len(raw_frame) == gstreamer_frame_size:
                    frame = np.frombuffer(raw_frame, dtype=np.uint8).reshape((gstreamer_height, gstreamer_width, 3))
                    ret = True
            elif cap and cap.isOpened():
                ret, frame = cap.read()

            if not ret:
                # Signal read failure / end of stream
                try:
                    self.frame_queue.put(None, timeout=0.5)
                except Full:
                    pass
                time.sleep(0.05)
                continue

            try:
                self.frame_queue.put_nowait(frame)
            except Full:
                # Drop oldest frame to make space for the fresh one
                try:
                    self.frame_queue.get_nowait()
                except Empty:
                    pass
                try:
                    self.frame_queue.put_nowait(frame)
                except Full:
                    pass

        # Cleanup
        if cap:
            cap.release()
        if process:
            process.terminate()
            process.wait()


class StreamReceiver(threading.Thread):
    """
    Consumes frames from the VideoIngestionProcess queue.
    Synchronizes them with telemetry + inspection snapshots from the world model,
    and pushes FramePackets into the shared buffer.
    """

    def __init__(self, frame_buffer: FrameBuffer, world_model: WorldModel):
        super().__init__(daemon=True, name="StreamReceiver")
        self._frame_buffer = frame_buffer
        self._world = world_model
        self._source = settings.stream_source
        self._running = False
        self._connected = False
        self._ingestion_process = None
        self._frame_queue = None
        self._command_queue = None
        
        self._reconnect_base = settings.video_reconnect_base
        self._reconnect_max = settings.video_reconnect_max
        self._fps_cap = settings.video_target_fps
        self._frame_interval = 1.0 / self._fps_cap if self._fps_cap > 0 else 0.033

    @property
    def is_connected(self) -> bool:
        return self._connected

    @property
    def status(self) -> str:
        if self._connected:
            return "connected"
        if self._running:
            return "reconnecting"
        return "stopped"

    def stop(self):
        self._running = False
        self._disconnect()

    def run(self):
        self._running = True
        logger.info("StreamReceiver starting — source: %s", self._source)
        self._world.update_stream(status="connecting")

        backoff = self._reconnect_base
        while self._running:
            try:
                self._connect()
                backoff = self._reconnect_base
                self._capture_loop()
            except Exception as exc:
                logger.error("Stream error: %s", exc)
            finally:
                self._disconnect()

            if self._running:
                self._world.update_stream(status="reconnecting")
                logger.info("Reconnecting in %.1fs …", backoff)
                time.sleep(backoff)
                backoff = min(backoff * 2, self._reconnect_max)

        self._world.update_stream(status="stopped")
        logger.info("StreamReceiver stopped.")

    def _connect(self):
        # Clean up existing before creating new
        self._disconnect()
        self._frame_queue = mp.Queue(maxsize=10)
        self._command_queue = mp.Queue()
        self._ingestion_process = VideoIngestionProcess(self._source, self._frame_queue, self._command_queue)
        self._ingestion_process.start()
        self._connected = True
        self._world.update_stream(status="connected")
        logger.info("Connected to stream via Multiprocessing Process: %s", self._source)

    def _disconnect(self):
        self._connected = False
        if self._command_queue:
            try:
                self._command_queue.put_nowait("STOP")
            except Full:
                pass
        if self._ingestion_process:
            self._ingestion_process.join(timeout=2.0)
            if self._ingestion_process.is_alive():
                self._ingestion_process.terminate()
            self._ingestion_process = None

    def _capture_loop(self):
        fps_counter = 0
        fps_start = time.time()
        current_fps = 0.0
        consecutive_failures = 0

        while self._running and self._connected:
            try:
                # Block slightly waiting for a frame
                frame = self._frame_queue.get(timeout=1.0)
            except Empty:
                # Timeout, no frame received yet. Check if process is still alive.
                if self._ingestion_process and not self._ingestion_process.is_alive():
                    break
                continue

            if frame is None:
                # End of stream signaled
                consecutive_failures += 1
                if self._is_file_source():
                    logger.info("Video end-of-stream reached. Pausing playback.")
                    self._world.update_stream(status="completed")
                    while self._running and self._world.get_stream().get("status") == "completed":
                        time.sleep(0.5)
                    break

                if consecutive_failures > 15:
                    logger.warning("Stream read failed multiple times, reconnecting.")
                    break
                continue

            consecutive_failures = 0

            # Synchronize with world model snapshots
            telemetry_snap = self._world.get_telemetry_for_frame()
            inspection_snap = self._world.get_inspection_for_frame()
            mission = self._world.get_mission()
            mission_id = mission.get("mission_id") if mission["state"] == "recording" else None

            # Push synchronized frame packet
            packet = self._frame_buffer.push(
                frame=frame,
                telemetry_snapshot=telemetry_snap,
                inspection_snapshot=inspection_snap,
                mission_id=mission_id,
            )

            # Update world model
            self._world.set_current_frame(packet.frame_id)

            # FPS calculation
            fps_counter += 1
            elapsed = time.time() - fps_start
            if elapsed >= 1.0:
                current_fps = fps_counter / elapsed
                fps_counter = 0
                fps_start = time.time()

            self._world.update_stream(
                fps=current_fps,
                total_frames=self._frame_buffer.total_frames,
                dropped_frames=self._frame_buffer.dropped_frames,
            )

            time.sleep(self._frame_interval)

    def _is_file_source(self) -> bool:
        src = self._source.lower()
        return not (src.startswith("rtsp://") or src.startswith("webrtc://") or src.startswith("gstreamer:"))
