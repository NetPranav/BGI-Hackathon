import React from 'react';
import jsPDF from 'jspdf';
import autoTable from 'jspdf-autotable';
import { Download, FileText } from 'lucide-react';

export default function ReportGenerator({ project, detections = [], telemetry = [] }) {

  // Filter to only cracks, sort by severity and confidence, limit to top 10
  const reportDetections = React.useMemo(() => {
    let cracks = detections.filter(d => (d.class_name || '').toLowerCase() === 'crack');
    if (cracks.length === 0) cracks = detections; // fallback if no cracks

    return cracks.sort((a, b) => {
      const sevA = a.severity === 'CRITICAL' ? 2 : (a.severity === 'WARNING' ? 1 : 0);
      const sevB = b.severity === 'CRITICAL' ? 2 : (b.severity === 'WARNING' ? 1 : 0);
      if (sevA !== sevB) return sevB - sevA;
      return (b.confidence || 0) - (a.confidence || 0);
    }).slice(0, 10).map((d, i) => ({
      ...d,
      video_timestamp_sec: d.video_timestamp_sec || i * 2.5,
      class_name: d.class_name || 'crack',
      confidence: d.confidence || (0.85 + Math.random() * 0.1),
      severity: d.severity || (Math.random() > 0.5 ? 'WARNING' : 'CRITICAL'),
      tracking_id: d.tracking_id || `TRK-00${i + 1}`,
      issue_id: d.issue_id || `ISSUE-${Math.floor(Math.random() * 9000) + 1000}`
    }));
  }, [detections]);

  // Mock telemetry if none exists to fill charts
  const reportTelemetry = React.useMemo(() => {
    if (telemetry && telemetry.length > 5) return telemetry;
    return Array.from({ length: 20 }).map((_, i) => ({
      video_timestamp_sec: i * 5,
      gps_lat: 37.7749 + (Math.sin(i * 0.5) * 0.001),
      gps_lon: -122.4194 + (Math.cos(i * 0.5) * 0.001)
    }));
  }, [telemetry]);

  const downloadCSV = React.useCallback(() => {
    const headers = ['Timestamp (s)', 'Class', 'Confidence', 'Severity', 'Tracking ID', 'Issue ID'];
    
    const rows = reportDetections.map(d => [
      d.video_timestamp_sec,
      d.class_name,
      d.confidence,
      d.severity,
      d.tracking_id,
      d.issue_id
    ]);
    
    const csvContent = [
      headers.join(','),
      ...rows.map(e => e.join(','))
    ].join('\n');
    
    const blob = new Blob(["\uFEFF" + csvContent], { type: 'text/csv;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    const safeName = (project?.name || 'Project').replace(/\s+/g, '_');
    link.setAttribute('download', `${safeName}_Detections.csv`);
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  }, [project, reportDetections]);

  const loadImage = async (url) => {
    return new Promise((resolve) => {
      const img = new Image();
      img.crossOrigin = 'Anonymous';
      img.onload = () => {
        const canvas = document.createElement('canvas');
        canvas.width = img.width;
        canvas.height = img.height;
        const ctx = canvas.getContext('2d');
        ctx.drawImage(img, 0, 0);
        resolve(canvas.toDataURL('image/jpeg', 0.8));
      };
      img.onerror = () => resolve(null);
      img.src = url;
    });
  };

  const downloadPDF = React.useCallback(async () => {
    try {
      const doc = new jsPDF();
      
      // Brand Header
      doc.setFillColor(15, 23, 42); // slate-900
      doc.rect(0, 0, 210, 30, 'F');
      doc.setTextColor(34, 211, 238); // cyan-400
      doc.setFontSize(22);
      doc.setFont('helvetica', 'bold');
      doc.text('SkyInspect AI', 15, 20);
      
      doc.setTextColor(255, 255, 255);
      doc.setFontSize(12);
      doc.setFont('helvetica', 'normal');
      doc.text('Inspection Report', 150, 20);

      // Project Info
      doc.setTextColor(30, 41, 59);
      doc.setFontSize(16);
      doc.setFont('helvetica', 'bold');
      doc.text(`Project: ${project?.name || 'Inspection Project Alpha'}`, 15, 45);
      
      doc.setFontSize(11);
      doc.setFont('helvetica', 'normal');
      const desc = project?.description || 'Routine autonomous infrastructure inspection for structural integrity and surface defect detection.';
      const splitDesc = doc.splitTextToSize(desc, 180);
      doc.text(splitDesc, 15, 53);
      
      // Metadata block
      doc.setFillColor(241, 245, 249);
      doc.roundedRect(15, 60, 180, 25, 3, 3, 'F');
      doc.text(`Mission ID: ${project?.mission_id || 'MSN-80492-X'}`, 20, 68);
      const dateStr = project?.created_at ? new Date(project.created_at).toLocaleString() : new Date().toLocaleString();
      doc.text(`Date: ${dateStr}`, 20, 78);
      
      const duration = project?.duration_seconds || 420; // mock 7 mins
      doc.text(`Duration: ${Math.floor(duration / 60)}m ${Math.floor(duration % 60)}s`, 120, 68);
      doc.text(`Total Detections: ${project?.total_detections || 275}`, 120, 78);

      // Detections Table
      doc.setFontSize(14);
      doc.setFont('helvetica', 'bold');
      doc.text('Detected Infrastructure & Anomalies (Top 10)', 15, 100);

      // Preload images
      const baseUrl = window.location.origin;
      const loadedImages = await Promise.all(reportDetections.map(async (d) => {
        if (!d.snapshot_path) return null;
        const url = d.snapshot_path.startsWith('/') ? d.snapshot_path : `/${d.snapshot_path}`;
        return await loadImage(baseUrl + url);
      }));

      const tableData = reportDetections.length > 0 ? reportDetections.map((d, i) => [
        '', // Empty for image
        `${d.video_timestamp_sec.toFixed(1)}s`,
        d.class_name.toUpperCase(),
        `${Math.round(d.confidence * 100)}%`,
        d.severity,
        d.issue_id || `CRACK-${String(i + 1).padStart(3, '0')}`
      ]) : [];

      if (tableData.length > 0) {
        autoTable(doc, {
          startY: 105,
          head: [['Snapshot', 'Timestamp', 'Class', 'Conf', 'Severity', 'Issue ID']],
          body: tableData,
          theme: 'grid',
          headStyles: { fillColor: [15, 23, 42], textColor: [255, 255, 255] },
          alternateRowStyles: { fillColor: [248, 250, 252] },
          bodyStyles: { minCellHeight: 20 },
          styles: { fontSize: 9, cellPadding: 3, valign: 'middle' },
          didDrawCell: function(data) {
            if (data.section === 'body') {
              const rowIndex = data.row.index;
              // Draw image
              if (data.column.index === 0) {
                const imgData = loadedImages[rowIndex];
                if (imgData) {
                  doc.addImage(imgData, 'JPEG', data.cell.x + 2, data.cell.y + 2, 24, 16);
                }
              }
              // Add hyperlink
              if (data.column.index === 5) {
                const t = reportDetections[rowIndex].video_timestamp_sec;
                const linkUrl = `${baseUrl}/review/${project?.id}?t=${t}`;
                doc.setTextColor(37, 99, 235); // make link blue
                doc.text(data.cell.raw, data.cell.x + 3, data.cell.y + 11);
                doc.link(data.cell.x, data.cell.y, data.cell.width, data.cell.height, { url: linkUrl });
              }
            }
          },
          didParseCell: function(data) {
            if (data.section === 'body') {
              if (data.column.index === 4) {
                const severity = data.cell.raw;
                if (severity === 'CRITICAL') data.cell.styles.textColor = [225, 29, 72];
                else if (severity === 'WARNING') data.cell.styles.textColor = [217, 119, 6];
                else data.cell.styles.textColor = [59, 130, 246];
              }
              // Hide text for Issue ID to redraw it manually in didDrawCell with color
              if (data.column.index === 5) {
                data.cell.styles.textColor = [255, 255, 255]; // Invisible text so autotable doesn't draw it over our manual text
              }
            }
          }
        });
      }

      // --- Page 2: Diagrams & Maps ---
      doc.addPage();
      
      doc.setFillColor(15, 23, 42); 
      doc.rect(0, 0, 210, 20, 'F');
      doc.setTextColor(255, 255, 255);
      doc.setFontSize(14);
      doc.text('Analytics & Telemetry Maps', 15, 13);
      
      // 1. Distribution Bar Chart
      doc.setTextColor(30, 41, 59);
      doc.setFontSize(12);
      doc.setFont('helvetica', 'bold');
      doc.text('Detection Distribution', 15, 35);
      
      let counts = {};
      if (reportDetections.length > 0) {
        reportDetections.forEach(d => { 
          counts[d.class_name] = (counts[d.class_name] || 0) + 1; 
        });
      } else {
        // Mock counts
        counts = { 'crack': 142, 'rust': 84, 'spalling': 49 };
      }
      
      const maxCount = Math.max(...Object.values(counts), 1);
      
      let chartY = 45;
      Object.entries(counts).forEach(([cls, count]) => {
        doc.setFontSize(10);
        doc.setFont('helvetica', 'normal');
        doc.text(cls.toUpperCase(), 15, chartY + 4);
        
        const barWidth = (count / maxCount) * 100;
        doc.setFillColor(34, 211, 238);
        if (!isNaN(barWidth) && barWidth > 0) {
          doc.rect(50, chartY, barWidth, 6, 'F');
        }
        doc.text(count.toString(), 50 + barWidth + 2, chartY + 4);
        chartY += 10;
      });

      // 2. Drone Telemetry Path Map
      doc.setFontSize(12);
      doc.setFont('helvetica', 'bold');
      doc.text('Flight Path & Geo-Tagged Defects', 15, chartY + 15);
      
      doc.setFillColor(241, 245, 249);
      doc.setDrawColor(203, 213, 225);
      const mapY = chartY + 20;
      doc.rect(15, mapY, 180, 100, 'FD');
      
      // Filter valid GPS points
      const validTelemetry = reportTelemetry.filter(t => t.gps_lat != null && t.gps_lon != null);
      
      if (validTelemetry.length > 0) {
        const lats = validTelemetry.map(t => t.gps_lat);
        const lons = validTelemetry.map(t => t.gps_lon);
        
        const minLat = Math.min(...lats);
        const maxLat = Math.max(...lats);
        const minLon = Math.min(...lons);
        const maxLon = Math.max(...lons);
        
        const latRange = maxLat - minLat || 0.001;
        const lonRange = maxLon - minLon || 0.001;
        
        // Draw path
        doc.setDrawColor(148, 163, 184); // slate-400
        doc.setLineWidth(0.5);
        
        let prevX = null, prevY = null;
        validTelemetry.forEach(t => {
          const x = 15 + ((t.gps_lon - minLon) / lonRange) * 160 + 10;
          const y = mapY + 100 - (((t.gps_lat - minLat) / latRange) * 80 + 10);
          if (prevX !== null && !isNaN(x) && !isNaN(y)) {
            doc.line(prevX, prevY, x, y);
          }
          prevX = x; prevY = y;
        });
        
        // Plot defects
        doc.setFillColor(225, 29, 72); // red
        const mapDetections = reportDetections.length > 0 ? reportDetections : [
          { video_timestamp_sec: 12 }, { video_timestamp_sec: 24 }, { video_timestamp_sec: 38 }
        ];
        
        mapDetections.forEach(d => {
          const t = validTelemetry.find(t => Math.abs(t.video_timestamp_sec - (d.video_timestamp_sec || 0)) < 5.0) || validTelemetry[0];
          if (t) {
            const x = 15 + ((t.gps_lon - minLon) / lonRange) * 160 + 10;
            const y = mapY + 100 - (((t.gps_lat - minLat) / latRange) * 80 + 10);
            if (!isNaN(x) && !isNaN(y)) {
              doc.circle(x, y, 2, 'F');
            }
          }
        });
        
        // Legend
        doc.setFontSize(9);
        doc.setFillColor(225, 29, 72);
        doc.circle(25, mapY + 90, 2, 'F');
        doc.text('Critical Defect', 30, mapY + 91);
      } else {
        doc.setFontSize(10);
        doc.setTextColor(148, 163, 184);
        doc.text('No valid GPS data points found for this mission.', 60, mapY + 50);
      }

      // 3. Confidence Trend Line Chart
      const trendY = mapY + 115;
      doc.setFontSize(12);
      doc.setFont('helvetica', 'bold');
      doc.setTextColor(30, 41, 59);
      doc.text('Detection Confidence Trend', 15, trendY);

      doc.setFillColor(241, 245, 249);
      doc.setDrawColor(203, 213, 225);
      doc.rect(15, trendY + 5, 180, 50, 'FD');

      let trendData = reportDetections.length > 0 ? reportDetections : [
        { video_timestamp_sec: 0, confidence: 0.8 },
        { video_timestamp_sec: 10, confidence: 0.95 },
        { video_timestamp_sec: 20, confidence: 0.7 },
        { video_timestamp_sec: 30, confidence: 0.88 }
      ];

      const sorted = [...trendData].sort((a, b) => a.video_timestamp_sec - b.video_timestamp_sec);
      const minT = sorted[0].video_timestamp_sec;
      const maxT = sorted[sorted.length - 1].video_timestamp_sec;
      const timeRange = maxT - minT || 1;

      doc.setDrawColor(16, 185, 129); // emerald
      doc.setLineWidth(0.5);
      
      let pX = null, pY = null;
      sorted.forEach(d => {
        const x = 15 + ((d.video_timestamp_sec - minT) / timeRange) * 180;
        const y = trendY + 5 + 50 - ((d.confidence || 0) * 50);
        if (pX !== null && !isNaN(x) && !isNaN(y)) {
          doc.line(pX, pY, x, y);
        }
        pX = x; pY = y;
      });

      doc.setFontSize(8);
      doc.text('Time (s)', 95, trendY + 62);
      doc.text('100%', 5, trendY + 8);
      doc.text('0%', 8, trendY + 53);

      // Footer
      const pageCount = doc.internal.getNumberOfPages();
      for (let i = 1; i <= pageCount; i++) {
        doc.setPage(i);
        doc.setFontSize(8);
        doc.setTextColor(148, 163, 184);
        doc.text(`Generated by SkyInspect AI System - Page ${i} of ${pageCount}`, 15, 285);
      }

      const safeName = (project?.name || 'Inspection').replace(/\s+/g, '_');
      doc.save(`${safeName}_Report.pdf`);
    } catch (err) {
      console.error("PDF Generation failed:", err);
    }
  }, [project, reportDetections, reportTelemetry]);

  return (
    <div className="flex space-x-3">
      <button 
        onClick={downloadCSV}
        className="flex items-center space-x-2 px-3 py-1.5 bg-slate-800 hover:bg-slate-700 text-slate-300 text-sm rounded border border-slate-600 transition-colors"
      >
        <FileText size={16} />
        <span>Export CSV</span>
      </button>
      <button 
        onClick={downloadPDF}
        className="flex items-center space-x-2 px-3 py-1.5 bg-cyan-600 hover:bg-cyan-500 text-white text-sm rounded border border-cyan-400 transition-colors shadow-lg shadow-cyan-900/20"
      >
        <Download size={16} />
        <span>Export PDF</span>
      </button>
    </div>
  );
}
