import plotly.graph_objects as go
import numpy as np
import os

arc_x = np.linspace(0, 1, 50)
arc_y = np.linspace(0, 1, 50)
arc_z = np.linspace(0, 1, 50)

fig = go.Figure()

fig.add_trace(go.Scatter3d(
    x=arc_x, y=arc_y, z=arc_z,
    mode="lines",
    line=dict(color="#00d4ff", width=4),
    name="Transfer arc"
))

# Spacecraft
fig.add_trace(go.Scatter3d(
    x=[arc_x[0]], y=[arc_y[0]], z=[arc_z[0]],
    mode="markers",
    marker=dict(size=8, symbol="diamond", color="#ffffff"),
    name="Spacecraft"
))

frames = []
for i in range(len(arc_x)):
    frames.append(go.Frame(
        data=[go.Scatter3d(x=[arc_x[i]], y=[arc_y[i]], z=[arc_z[i]])],
        name=f"frame{i}",
        traces=[1]
    ))
fig.frames = frames

fig.update_layout(
    updatemenus=[dict(
        type="buttons",
        showactive=False,
        y=1.05, x=0.05, xanchor="left", yanchor="top",
        buttons=[dict(
            label="Play",
            method="animate",
            args=[None, dict(frame=dict(duration=50, redraw=True), 
                                transition=dict(duration=0),
                                fromcurrent=True,
                                mode="immediate")]
        )]
    )]
)

fig.write_html("z:/Multi Objective trajectoy/test_anim.html")
print("Done")
