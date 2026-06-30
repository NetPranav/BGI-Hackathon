# 🚀 SkyInspect AI: Complete Pipeline Runbook

This guide explains exactly how to start the entire end-to-end inspection pipeline, from receiving the drone's ROS video feed to generating the final 3D reconstruction and AI defect reports.

---

## 🏗️ Terminal 1: The AI Backend Engine
This terminal runs the FastAPI server, which handles the incoming GStreamer video feed, runs the AI models (Grounding DINO, SAM2, defect detection), and manages the database.

1. Open a new PowerShell terminal.
2. Navigate to your project folder:
   ```powershell
   cd "A:\Project Folder\BGI Hacathon"
   ```
3. Activate the Python virtual environment:
   ```powershell
   .\backend\venv\Scripts\activate
   ```
4. Start the backend server:
   ```powershell
   python -m uvicorn backend.main:app --port 8000 --reload
   ```
> [!TIP]
> The backend automatically listens for the GStreamer video feed on **UDP Port 5000** as configured in your `.env` file. Wait until you see `InferencePipeline started` in the logs.

---

## 💻 Terminal 2: The React Frontend Dashboard
This terminal runs the Vite development server for your interactive web dashboard.

1. Open a **second** PowerShell terminal.
2. Navigate to the frontend directory:
   ```powershell
   cd "A:\Project Folder\BGI Hacathon\frontend"
   ```
3. Start the development server:
   ```powershell
   npm run dev
   ```
> [!NOTE]
> Vite will give you a local URL (usually `http://localhost:5173` or `5174`). Ctrl+Click the link to open the SkyInspect dashboard in your browser.

---

## 🚁 Terminal 3: The Drone / ROS Feed (If testing locally)
If you are connected to the actual drone, the drone should already be broadcasting its video feed to your IP on port 5000. 

If you need to **simulate** the drone feed from a local video file (for testing), open a **third** PowerShell terminal and run:
```powershell
gst-launch-1.0 filesrc location="C:\path\to\your\test_video.mp4" ! decodebin ! videoconvert ! x264enc tune=zerolatency ! rtph264pay ! udpsink host=127.0.0.1 port=5000
```

---

## 🎮 How to Run an Inspection Workflow

Now that all terminals are running, here is how you use the system:

1. **Start the Mission**: 
   - Go to your browser (`http://localhost:5173`).
   - Click **+ New Project**.
   - Enter a name (e.g., "Bridge Pillar Inspection") and click **Start Live Inspection**.
   
2. **Monitor Live Feed**: 
   - You will be taken to the `/live` dashboard. 
   - You will see the incoming ROS video feed with **live bounding boxes** drawn by the AI engine as it detects cracks, rust, or structural elements.

3. **Complete & Build**:
   - Once the drone has finished its flight path, click the red **⏹ Stop & Build Project** button in the Mission Panel.
   - The backend will immediately compile all detections, extract high-res snapshots, and bundle the telemetry into a saved project.

4. **Review Results**:
   - You will be automatically redirected to the **Project Review** page.
   - Here, you can scrub through the synced video, browse the Defect Gallery, and click on any specific crack to jump exactly to where it was found in the video timeline!

> [!IMPORTANT]
> If you want to trigger the **COLMAP 3D Reconstruction**, make sure the mission captured enough frames (snapshots), and the backend's reconstruction engine will process those snapshots into a 3D point cloud in the background.
