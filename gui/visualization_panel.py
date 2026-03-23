"""
visualization_panel.py
Visualization Panel for SpaceNet Navigator.
Renders 3D orbit trajectories and Pareto front scatter using Plotly + QWebEngineView.
"""

import json
from typing import List, Optional

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QSplitter,
    QLabel, QGroupBox, QSlider, QPushButton, QFrame, QSizePolicy
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWebEngineWidgets import QWebEngineView

import numpy as np
import plotly.graph_objects as go
import plotly.io as pio

from core.trajectory_generator import TrajectoryCandidate
from data.planet_data import PLANETS


class VisualizationPanel(QWidget):
    """
    Visualization panel with:
    - Left: 3D orbital trajectory view (Plotly)
    - Right: Pareto front scatter plot (Plotly)
    - Bottom: Interactive priority slider
    """

    trajectory_selected = pyqtSignal(int)  # emits trajectory id

    def __init__(self, parent=None):
        super().__init__(parent)
        self._pareto: List[TrajectoryCandidate] = []
        self._selected_id: Optional[int] = None
        self._config: dict = {}
        self._build_ui()

    def set_config(self, config: dict):
        self._config = config

    def update_pareto(self, pareto: List[TrajectoryCandidate]):
        self._pareto = pareto
        self._render_pareto()
        if pareto:
            self.priority_slider.setValue(50)
            self._on_slider_changed(50)

    def select_trajectory(self, traj_id: int):
        for t in self._pareto:
            if t.id == traj_id:
                self._render_trajectory(t)
                self._selected_id = traj_id
                self.trajectory_selected.emit(traj_id)
                break

    # ------------------------------------------------------------------
    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(20, 20, 20, 20)

        hdr = QLabel("🌌  Mission Visualization")
        hdr.setStyleSheet("font-size: 16px; font-weight: 800; color: #00d4ff;")
        layout.addWidget(hdr)

        # ---- Main split view ----
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setChildrenCollapsible(False)

        # Left: 3D trajectory
        left_frame = QGroupBox("🚀  3D Orbital Trajectory")
        left_lay = QVBoxLayout(left_frame)
        self.view_3d = QWebEngineView()
        self.view_3d.setMinimumSize(480, 420)
        self.view_3d.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        left_lay.addWidget(self.view_3d)
        splitter.addWidget(left_frame)

        # Right: Pareto front
        right_frame = QGroupBox("📊  Pareto Front  (∆v vs TOF)")
        right_lay = QVBoxLayout(right_frame)
        self.view_pareto = QWebEngineView()
        self.view_pareto.setMinimumSize(420, 420)
        self.view_pareto.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        right_lay.addWidget(self.view_pareto)
        splitter.addWidget(right_frame)

        splitter.setSizes([550, 450])
        layout.addWidget(splitter, 1)

        # ---- Priority Slider ----
        slider_grp = QGroupBox("⚡  Interactive Priority Explorer")
        sg = QVBoxLayout(slider_grp)

        slider_row = QHBoxLayout()
        lbl_fuel = QLabel("⛽ Fuel Priority")
        lbl_fuel.setStyleSheet("color: #40ff90; font-weight: 700;")
        self.priority_slider = QSlider(Qt.Orientation.Horizontal)
        self.priority_slider.setRange(0, 100)
        self.priority_slider.setValue(50)
        self.priority_slider.setToolTip("Move left for fuel-optimal, right for time-optimal trajectory")
        self.priority_slider.valueChanged.connect(self._on_slider_changed)
        lbl_time = QLabel("⏱️ Time Priority")
        lbl_time.setStyleSheet("color: #ffd040; font-weight: 700;")

        slider_row.addWidget(lbl_fuel)
        slider_row.addWidget(self.priority_slider, 1)
        slider_row.addWidget(lbl_time)
        sg.addLayout(slider_row)

        self.lbl_slider_hint = QLabel(
            "Move the slider to explore trade-offs between fuel efficiency and transit speed. "
            "The best matching Pareto solution will be highlighted."
        )
        self.lbl_slider_hint.setWordWrap(True)
        self.lbl_slider_hint.setStyleSheet("color: #5a8ab0; font-size: 12px;")
        sg.addWidget(self.lbl_slider_hint)

        layout.addWidget(slider_grp)

        # Initial empty renders
        self._render_empty_3d()
        self._render_empty_pareto()

    # ------------------------------------------------------------------
    # Rendering
    # ------------------------------------------------------------------

    def _html_from_figure(self, fig: go.Figure, auto_play: bool = False) -> str:
        html = pio.to_html(
            fig,
            include_plotlyjs="cdn",
            full_html=True,
            config={"displayModeBar": False, "responsive": True},
        )
        if auto_play:
            # Inject JS to automatically click the play button after Plotly renders
            js_snippet = """
            <script>
            setTimeout(function() {
                var playBtns = document.querySelectorAll('.updatemenu-button');
                for (var i=0; i<playBtns.length; i++) {
                    if (playBtns[i].textContent.includes('Play')) {
                        playBtns[i].dispatchEvent(new MouseEvent('click', {bubbles: true}));
                        break;
                    }
                }
            }, 800);
            </script>
            """
            html = html.replace('</body>', js_snippet + '</body>')
        return html

    def _render_empty_3d(self):
        fig = go.Figure()
        self._style_3d_figure(fig)
        fig.add_annotation(
            text="Run optimization to view trajectory",
            xref="paper", yref="paper",
            x=0.5, y=0.5, showarrow=False,
            font=dict(color="#5a8ab0", size=16),
        )
        self.view_3d.setHtml(self._html_from_figure(fig))

    def _render_empty_pareto(self):
        fig = go.Figure()
        self._style_2d_figure(fig)
        fig.add_annotation(
            text="Run optimization to view Pareto front",
            xref="paper", yref="paper",
            x=0.5, y=0.5, showarrow=False,
            font=dict(color="#5a8ab0", size=14),
        )
        self.view_pareto.setHtml(self._html_from_figure(fig))

    def _render_trajectory(self, traj: TrajectoryCandidate):
        launch = self._config.get("launch_body", "Earth")
        target = self._config.get("target_body", "Mars")

        html = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <style>
        body {{ margin: 0; overflow: hidden; background-color: #000; font-family: 'Segoe UI', Arial, sans-serif; }}
        #canvas-container {{ width: 100vw; height: 100vh; }}
        .ui-panel {{ position: absolute; pointer-events: auto; color: white; }}
        #top-right {{ top: 15px; right: 20px; }}
        .title {{ position: absolute; top: 10px; width: 100%; text-align: center; color: #00ffff; font-weight: bold; font-size: 14px; pointer-events: none; text-shadow: 0px 0px 8px #000; }}
        #info-bar {{ position: absolute; bottom: 20px; left: 20px; background: rgba(10,14,26,0.85); padding: 6px 18px; border-radius: 6px; border: 1px solid #1a3a60; color: #c0d4f0; font-family: monospace; font-size: 13px; }}
        button {{ background: rgba(26, 58, 96, 0.8); color: #00ffff; border: 1px solid #00ffff; padding: 6px 12px; border-radius: 4px; cursor: pointer; font-weight: bold; transition: all 0.2s; }}
        button:hover {{ background: rgba(0, 255, 255, 0.2); box-shadow: 0 0 10px rgba(0,255,255,0.3); }}
    </style>
</head>
<body>
    <div class="title">Trajectory #{traj.id} — {launch} → {target}</div>
    <div id="canvas-container"></div>
    <div id="top-right" class="ui-panel">
        <button id="resetBtn">🏠 Reset View</button>
    </div>
    <div id="info-bar">
        ∆v = {traj.dv_kms:.3f} km/s &nbsp;|&nbsp; TOF = {traj.tof_days:.1f} days &nbsp;|&nbsp; Risk = {traj.risk_score:.3f}
    </div>

    <script src="https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js"></script>
    <script src="https://cdn.jsdelivr.net/npm/three@0.128.0/examples/js/controls/OrbitControls.js"></script>

    <script>
        const scene = new THREE.Scene();
        const camera = new THREE.PerspectiveCamera(45, window.innerWidth / window.innerHeight, 0.1, 1000);
        camera.position.set(0, 1.5, 4);

        const renderer = new THREE.WebGLRenderer({{ antialias: true, alpha: true }});
        renderer.setSize(window.innerWidth, window.innerHeight);
        document.getElementById('canvas-container').appendChild(renderer.domElement);

        const controls = new THREE.OrbitControls(camera, renderer.domElement);
        controls.enableDamping = true;
        controls.dampingFactor = 0.05;
        
        // Lighting setup to mimic sun illumination
        scene.add(new THREE.AmbientLight(0x222222));
        const sunLight = new THREE.DirectionalLight(0xfffdfa, 1.5);
        sunLight.position.set(5, 2, 5);
        scene.add(sunLight);

        // Determine Planet Texture
        const textureLoader = new THREE.TextureLoader();
        window.planetGeo = new THREE.SphereGeometry(1, 64, 64);
        var planetGeo = window.planetGeo;
        let txUrl = 'https://upload.wikimedia.org/wikipedia/commons/thumb/c/cd/Land_ocean_ice_2048.jpg/1024px-Land_ocean_ice_2048.jpg';
        if ('{launch}' === 'Mars' || '{target}' === 'Mars') {{
            txUrl = 'https://upload.wikimedia.org/wikipedia/commons/thumb/0/02/OSIRIS_Mars_true_color.jpg/1024px-OSIRIS_Mars_true_color.jpg';
        }} else if ('{launch}' === 'Moon' || '{target}' === 'Moon') {{
            txUrl = 'https://upload.wikimedia.org/wikipedia/commons/thumb/d/db/Moonmap_from_clementine_data.png/1024px-Moonmap_from_clementine_data.png';
        }}
        
        const planetMat = new THREE.MeshPhongMaterial({{
            map: textureLoader.load(txUrl),
            specular: new THREE.Color(0x333333),
            shininess: 10
        }});
        const planet = new THREE.Mesh(window.planetGeo, planetMat);
        scene.add(planet);

        // Subtly glowing atmosphere edge (only for Earth and Mars)
        if ('{launch}' === 'Earth' || '{target}' === 'Earth' || '{launch}' === 'Mars' || '{target}' === 'Mars') {{
            const atmosGeo = new THREE.SphereGeometry(1.02, 64, 64);
            const atmosMat = new THREE.MeshBasicMaterial({{
                color: ('{launch}' === 'Mars' || '{target}' === 'Mars') ? 0xc1440e : 0x4fa8d5, 
                transparent: true, opacity: 0.15, side: THREE.BackSide
            }});
            scene.add(new THREE.Mesh(atmosGeo, atmosMat));
        }}

        // Deep space stars
        const starsGeo = new THREE.BufferGeometry();
        const starsCount = 4000;
        const posArray = new Float32Array(starsCount * 3);
        const r_star = 150;
        for(let i=0; i<starsCount; i++) {{
            const u = Math.random() * 2 * Math.PI;
            const v = Math.acos(Math.random() * 2 - 1);
            posArray[i*3] = r_star * Math.sin(v) * Math.cos(u);
            posArray[i*3+1] = r_star * Math.sin(v) * Math.sin(u);
            posArray[i*3+2] = r_star * Math.cos(v);
        }}
        starsGeo.setAttribute('position', new THREE.BufferAttribute(posArray, 3));
        const starsMat = new THREE.PointsMaterial({{size: 0.2, color: 0xffffff, transparent: true, opacity: 0.8}});
        scene.add(new THREE.Points(starsGeo, starsMat));

        // Parking Orbit
        const parkCurve = new THREE.EllipseCurve(0, 0, 1.2, 1.2, 0, 2*Math.PI, false, 0);
        const parkGeo = new THREE.BufferGeometry().setFromPoints(parkCurve.getPoints(100));
        const parkMat = new THREE.LineBasicMaterial({{ color: 0x00ffff, transparent: true, opacity: 0.3 }});
        const parkLine = new THREE.Line(parkGeo, parkMat);
        parkLine.rotation.x = Math.PI / 2;
        scene.add(parkLine);

        // Hohmann Transfer Arc
        const transferCurve = new THREE.CubicBezierCurve3(
            new THREE.Vector3(1.2, 0, 0),
            new THREE.Vector3(3.5, 0, -1.5),
            new THREE.Vector3(4.0, 0, -4.5),
            new THREE.Vector3(0.0, 0, -7.0) 
        );
        const tfPts = transferCurve.getPoints(100);
        const tfGeo = new THREE.BufferGeometry().setFromPoints(tfPts);
        const tfMat = new THREE.LineBasicMaterial({{ color: 0x00ffff, linewidth: 2 }});
        scene.add(new THREE.Line(tfGeo, tfMat));

        // Spacecraft animation along trajectory
        const scGeo = new THREE.SphereGeometry(0.06, 16, 16);
        const spacecraft = new THREE.Mesh(scGeo, new THREE.MeshBasicMaterial({{ color: 0x00ffff }}));
        scene.add(spacecraft);

        let t = 0;

        document.getElementById('resetBtn').onclick = (e) => {{
            controls.reset();
            camera.position.set(0, 1.5, 4);
        }};

        window.addEventListener('resize', () => {{
            camera.aspect = window.innerWidth / window.innerHeight;
            camera.updateProjectionMatrix();
            renderer.setSize(window.innerWidth, window.innerHeight);
        }});

        function animate() {{
            requestAnimationFrame(animate);
            controls.update();
            planet.rotation.y += 0.0005;
            
            // Move spacecraft along the Hohmann transfer arc
            t = (t + 0.002) % 2.0;
            const u = t > 1.0 ? 2.0 - t : t; // Ping-pong back and forth
            const pt = transferCurve.getPoint(u);
            spacecraft.position.copy(pt);
            
            renderer.render(scene, camera);
        }}
        
        animate();
    </script>
</body>
</html>"""

        self.view_3d.setHtml(html)

    def _render_pareto(self):
        if not self._pareto:
            return
        dv   = [t.dv_kms   for t in self._pareto]
        tof  = [t.tof_days for t in self._pareto]
        risk = [t.risk_score for t in self._pareto]
        ids  = [t.id       for t in self._pareto]
        rob  = [t.robustness for t in self._pareto]

        # Color by risk
        risk_colors = [
            "#40ff90" if r < 0.2 else
            "#a0ff40" if r < 0.4 else
            "#ffd040" if r < 0.6 else
            "#ff8040" if r < 0.8 else "#ff4060"
            for r in risk
        ]

        fig = go.Figure()

        # Background scatter
        fig.add_trace(go.Scatter3d(
            x=tof, y=dv, z=risk,
            mode="markers",
            marker=dict(
                color=risk_colors,
                size=5,
                line=dict(color="rgba(255,255,255,0.4)", width=1),
                opacity=0.85,
            ),
            text=[
                f"<b>#{i}</b><br>TOF={t:.1f} d<br>∆v={d:.3f} km/s<br>"
                f"Risk={r:.3f}<br>Robustness={rb*100:.1f}%"
                for i, d, t, r, rb in zip(ids, dv, tof, risk, rob)
            ],
            hovertemplate="%{text}<extra></extra>",
            name="Pareto Solutions",
        ))

        # Connect with line (Pareto front)
        sorted_pts = sorted(zip(tof, dv, risk), key=lambda p: p[0])
        stof = [p[0] for p in sorted_pts]
        sdv  = [p[1] for p in sorted_pts]
        srisk= [p[2] for p in sorted_pts]
        fig.add_trace(go.Scatter3d(
            x=stof, y=sdv, z=srisk,
            mode="lines",
            line=dict(color="rgba(0,212,255,0.3)", width=2, dash="dot"),
            showlegend=False, hoverinfo="skip",
        ))

        # Highlight selected
        if self._selected_id is not None:
            sel = next((t for t in self._pareto if t.id == self._selected_id), None)
            if sel:
                fig.add_trace(go.Scatter3d(
                    x=[sel.tof_days], y=[sel.dv_kms], z=[sel.risk_score],
                    mode="markers",
                    marker=dict(color="#ffffff", size=8, symbol="diamond",
                                line=dict(color="#00d4ff", width=2)),
                    name=f"Selected #{sel.id}",
                    hovertemplate=f"<b>Selected Trajectory #{sel.id}</b><extra></extra>",
                ))

        self._style_3d_figure(fig)
        fig.update_layout(
            scene=dict(
                xaxis_title="Flight Time (days)",
                yaxis_title="Delta-V (km/s)",
                zaxis_title="Risk Factor"
            ),
            title=dict(
                text="Pareto Front: Fuel vs Time vs Risk",
                font=dict(color="#00d4ff", size=13),
                x=0.5,
            ),
            legend=dict(
                font=dict(color="#c0d4f0", size=11),
                bgcolor="rgba(10,14,26,0.8)",
                bordercolor="#1a3a60",
                borderwidth=1,
            ),
        )
        self.view_pareto.setHtml(self._html_from_figure(fig))

    # ------------------------------------------------------------------
    # Slider
    # ------------------------------------------------------------------

    def _on_slider_changed(self, value: int):
        if not self._pareto:
            return
        # value 0 = fuel priority (min dv), 100 = time priority (min tof)
        fuel_w = (100 - value) / 100.0
        time_w = value / 100.0

        # Normalize objectives
        dvs  = np.array([t.dv_kms    for t in self._pareto])
        tofs = np.array([t.tof_days  for t in self._pareto])
        dv_norm  = (dvs  - dvs.min())  / (dvs.max()  - dvs.min()  + 1e-9)
        tof_norm = (tofs - tofs.min()) / (tofs.max() - tofs.min() + 1e-9)

        scores = fuel_w * dv_norm + time_w * tof_norm
        best_idx = int(np.argmin(scores))
        best = self._pareto[best_idx]

        fuel_pct = int(fuel_w * 100)
        time_pct = int(time_w * 100)
        self.lbl_slider_hint.setText(
            f"Priority:  ⛽ Fuel {fuel_pct}%  ·  ⏱️ Time {time_pct}%\n"
            f"→  Best match: Trajectory #{best.id} "
            f"(∆v={best.dv_kms:.3f} km/s, TOF={best.tof_days:.1f} d)"
        )
        self._selected_id = best.id
        self._render_pareto()
        self._render_trajectory(best)   # update 3D animated view

    # ------------------------------------------------------------------
    # Figure Styling
    # ------------------------------------------------------------------

    _BG = "#0a0e1a"
    _PAPER = "#0d1220"
    _GRID  = "#1a2840"
    _FONT  = dict(color="#c0d4f0", family="Segoe UI, Arial")

    def _style_3d_figure(self, fig: go.Figure):
        # Add starry background
        bg_r = 4.0
        u = np.random.uniform(0, 2 * np.pi, 2000)
        v = np.arccos(np.random.uniform(-1, 1, 2000))
        star_x = bg_r * np.sin(v) * np.cos(u)
        star_y = bg_r * np.sin(v) * np.sin(u)
        star_z = bg_r * np.cos(v)
        fig.add_trace(go.Scatter3d(
            x=star_x, y=star_y, z=star_z,
            mode="markers",
            marker=dict(size=1.5, color="white", opacity=0.7),
            hoverinfo="skip",
            showlegend=False
        ))

        # Completely transparent background simulating deep space void
        fig.update_layout(
            paper_bgcolor="#000000",
            plot_bgcolor="#000000",
            font=self._FONT,
            margin=dict(l=0, r=0, t=0, b=0),
            scene=dict(
                bgcolor="#000000",
                xaxis=dict(title="", showgrid=False, zeroline=False, showticklabels=False, showbackground=False),
                yaxis=dict(title="", showgrid=False, zeroline=False, showticklabels=False, showbackground=False),
                zaxis=dict(title="", showgrid=False, zeroline=False, showticklabels=False, showbackground=False),
                camera=dict(eye=dict(x=1.5, y=1.2, z=0.8)),
            ),
        )

    def _style_2d_figure(self, fig: go.Figure):
        fig.update_layout(
            paper_bgcolor=self._BG,
            plot_bgcolor=self._PAPER,
            font=self._FONT,
            margin=dict(l=50, r=20, t=50, b=50),
            xaxis=dict(
                color="#5a9ad0",
                gridcolor=self._GRID,
                showgrid=True,
                zeroline=False,
            ),
            yaxis=dict(
                color="#5a9ad0",
                gridcolor=self._GRID,
                showgrid=True,
                zeroline=False,
            ),
        )
