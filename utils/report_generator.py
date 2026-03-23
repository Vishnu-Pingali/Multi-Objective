"""
report_generator.py
PDF report generator for SpaceNet Navigator.
Uses reportlab to produce a formatted mission trajectory report.
"""

import os
from typing import List, Dict, Any
from datetime import datetime

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Table, TableStyle,
    Spacer, HRFlowable
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT

from core.trajectory_generator import TrajectoryCandidate


# ---- Color palette ----
DARK_BG   = colors.HexColor("#0a0e1a")
CYAN      = colors.HexColor("#00d4ff")
LIGHT_BLU = colors.HexColor("#5ab4e8")
GRID_CLR  = colors.HexColor("#1e3a5f")
TEXT_CLR  = colors.HexColor("#c0d4f0")
GREEN     = colors.HexColor("#40ff90")
YELLOW    = colors.HexColor("#ffd040")
RED       = colors.HexColor("#ff4060")
WHITE     = colors.white
BLACK     = colors.HexColor("#0d1220")


def _risk_color(risk: float):
    if risk < 0.2: return GREEN
    if risk < 0.4: return colors.HexColor("#a0ff40")
    if risk < 0.6: return YELLOW
    if risk < 0.8: return colors.HexColor("#ff8040")
    return RED


def generate_pdf_report(
    pareto:   List[TrajectoryCandidate],
    config:   Dict[str, Any],
    filepath: str,
    selected_id: int = None
):
    """
    Generate a PDF mission report.

    Args:
        pareto   : List of Pareto-optimal trajectories
        config   : Mission configuration dict
        filepath : Output .pdf file path
    """
    doc = SimpleDocTemplate(
        filepath,
        pagesize=A4,
        leftMargin=2*cm, rightMargin=2*cm,
        topMargin=2*cm, bottomMargin=2*cm,
        title="SpaceNet Navigator — Mission Report",
        author="SpaceNet Navigator v1.0",
    )

    styles = getSampleStyleSheet()
    story = []

    # ---- Title page header ----
    title_style = ParagraphStyle(
        "Title",
        parent=styles["Title"],
        textColor=CYAN,
        fontSize=26,
        spaceAfter=6,
        alignment=TA_CENTER,
        fontName="Helvetica-Bold",
    )
    sub_style = ParagraphStyle(
        "Sub",
        parent=styles["Normal"],
        textColor=LIGHT_BLU,
        fontSize=12,
        spaceAfter=4,
        alignment=TA_CENTER,
    )
    body_style = ParagraphStyle(
        "Body",
        parent=styles["Normal"],
        textColor=colors.HexColor("#a0b8d0"),
        fontSize=11,
        spaceAfter=4,
    )
    section_style = ParagraphStyle(
        "Section",
        parent=styles["Heading2"],
        textColor=CYAN,
        fontSize=14,
        spaceBefore=12,
        spaceAfter=6,
        fontName="Helvetica-Bold",
    )

    story.append(Paragraph("🚀  SpaceNet Navigator", title_style))
    story.append(Paragraph("Hybrid Framework for Multi-Objective Spacecraft Trajectory Synthesis", sub_style))
    story.append(HRFlowable(width="100%", thickness=1, color=CYAN, spaceAfter=12))

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    story.append(Paragraph(f"Report Generated: {now}", sub_style))
    story.append(Spacer(1, 16))

    # ---- Mission Configuration ----
    story.append(Paragraph("Mission Configuration", section_style))
    mission_data = [
        ["Parameter", "Value"],
        ["Launch Body",       config.get("launch_body", "—")],
        ["Target Body",       config.get("target_body", "—")],
        ["Launch Date",       config.get("launch_date", "—")],
        ["Max ∆v Budget",     f"{config.get('max_dv_kms', '—')} km/s"],
        ["Max Time of Flight",f"{config.get('max_tof_days', '—')} days"],
        ["Population Size",   str(config.get("population", "—"))],
        ["Generations",       str(config.get("generations", "—"))],
        ["Candidates",        str(config.get("n_candidates", "—"))],
        ["MC Simulations",    str(config.get("mc_sims", "—"))],
        ["Flyby",             "Yes" if config.get("flyby") else "No"],
    ]
    story.append(_make_table(mission_data, col_widths=[8*cm, 8*cm]))
    story.append(Spacer(1, 18))

    # ---- Selected Trajectory (if any) ----
    if selected_id is not None:
        sel = next((t for t in pareto if t.id == selected_id), None)
        if sel:
            story.append(Paragraph(f"Active Selection: Trajectory #{sel.id}", section_style))
            story.append(Paragraph(
                f"You exported this report while actively viewing <b>Trajectory #{sel.id}</b> in the 3D visualizer. "
                f"This trajectory achieves a ∆v of <b>{sel.dv_kms:.4f} km/s</b> with a transit time of <b>{sel.tof_days:.1f} days</b>. "
                f"The AI Risk Assessment scored it at <b>{sel.risk_score:.3f}</b> with a Monte Carlo robustness of <b>{sel.robustness*100:.1f}%</b>.",
                body_style
            ))
            if sel.explanation:
                story.append(Spacer(1, 6))
                story.append(Paragraph(f"<b>AI Explainer:</b> {sel.explanation}", body_style))
            story.append(Spacer(1, 18))

    # ---- Results Summary ----
    story.append(Paragraph("Optimization Results Summary", section_style))

    if pareto:
        dvs  = [t.dv_kms    for t in pareto]
        tofs = [t.tof_days  for t in pareto]
        rsks = [t.risk_score for t in pareto]
        robs = [t.robustness for t in pareto]

        summary_data = [
            ["Metric",                "Value"],
            ["Pareto Solutions Found", str(len(pareto))],
            ["Min ∆v",                f"{min(dvs):.4f} km/s"],
            ["Max ∆v",                f"{max(dvs):.4f} km/s"],
            ["Min TOF",               f"{min(tofs):.1f} days"],
            ["Max TOF",               f"{max(tofs):.1f} days"],
            ["Min Risk",              f"{min(rsks):.4f}"],
            ["Max Risk",              f"{max(rsks):.4f}"],
            ["Mean Robustness",       f"{sum(robs)/len(robs)*100:.1f}%"],
        ]
        story.append(_make_table(summary_data, col_widths=[9*cm, 7*cm]))
        story.append(Spacer(1, 18))

        # ---- Pareto Front Table ----
        story.append(Paragraph(f"Pareto-Optimal Solutions (All {len(pareto)} Solutions)", section_style))

        header = ["#", "∆v (km/s)", "TOF (days)", "Risk", "Robustness", "Launch Date", "Arrival Date"]
        table_data = [header]

        # Sort by ∆v
        sorted_p = sorted(pareto, key=lambda t: t.dv_kms)
        for t in sorted_p:
            row = [
                str(t.id),
                f"{t.dv_kms:.4f}",
                f"{t.tof_days:.1f}",
                f"{t.risk_score:.4f}",
                f"{t.robustness*100:.1f}%",
                t.launch_date.strftime("%Y-%m-%d"),
                t.arrival_date.strftime("%Y-%m-%d"),
            ]
            table_data.append(row)

        col_ws = [1.5*cm, 2.5*cm, 2.5*cm, 2.0*cm, 2.5*cm, 3.5*cm, 3.5*cm]
        tbl = Table(table_data, colWidths=col_ws)
        tbl_style = TableStyle([
            # Header
            ("BACKGROUND",  (0,0), (-1,0), DARK_BG),
            ("TEXTCOLOR",   (0,0), (-1,0), CYAN),
            ("FONTNAME",    (0,0), (-1,0), "Helvetica-Bold"),
            ("FONTSIZE",    (0,0), (-1,0), 10),
            ("ALIGN",       (0,0), (-1,-1), "CENTER"),
            ("VALIGN",      (0,0), (-1,-1), "MIDDLE"),
            ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.HexColor("#0d1220"), colors.HexColor("#0a1828")]),
            ("TEXTCOLOR",   (0,1), (-1,-1), TEXT_CLR),
            ("FONTSIZE",    (0,1), (-1,-1), 9),
            ("GRID",        (0,0), (-1,-1), 0.5, GRID_CLR),
            ("TOPPADDING",  (0,0), (-1,-1), 5),
            ("BOTTOMPADDING",(0,0), (-1,-1), 5),
        ])
        tbl.setStyle(tbl_style)
        story.append(tbl)
        story.append(Spacer(1, 18))

        # ---- Best trajectories section ----
        story.append(Paragraph("Best Trajectory Highlights", section_style))
        best_dv   = min(pareto, key=lambda t: t.dv_kms)
        best_tof  = min(pareto, key=lambda t: t.tof_days)
        best_risk = min(pareto, key=lambda t: t.risk_score)

        for label, t, metric in [
            ("⛽ Minimum ∆v (Fuel Optimal)", best_dv,
             f"{t.dv_kms:.4f} km/s, TOF {t.tof_days:.1f} d, Risk {t.risk_score:.3f}"),
            ("⏱️ Minimum TOF (Fastest)",   best_tof,
             f"∆v {t.dv_kms:.4f} km/s, {t.tof_days:.1f} days, Risk {t.risk_score:.3f}"),
            ("🛡️ Minimum Risk (Safest)",   best_risk,
             f"∆v {t.dv_kms:.4f} km/s, TOF {t.tof_days:.1f} d, Risk {t.risk_score:.4f}"),
        ]:
            story.append(Paragraph(f"<b>{label}</b>: {metric}", body_style))

    # ---- Footer ----
    story.append(Spacer(1, 24))
    story.append(HRFlowable(width="100%", thickness=0.5, color=GRID_CLR))
    footer_style = ParagraphStyle("footer", parent=styles["Normal"],
                                  textColor=colors.HexColor("#3a5070"),
                                  fontSize=9, alignment=TA_CENTER)
    story.append(Paragraph(
        "Generated by SpaceNet Navigator v1.0  |  "
        "Hybrid Framework for Multi-Objective Spacecraft Trajectory Synthesis  |  "
        f"© {datetime.now().year}",
        footer_style,
    ))

    doc.build(story)


def _make_table(data, col_widths=None):
    tbl = Table(data, colWidths=col_widths)
    tbl.setStyle(TableStyle([
        ("BACKGROUND",  (0,0), (-1,0), DARK_BG),
        ("TEXTCOLOR",   (0,0), (-1,0), CYAN),
        ("FONTNAME",    (0,0), (-1,0), "Helvetica-Bold"),
        ("FONTSIZE",    (0,0), (-1,0), 11),
        ("ALIGN",       (0,0), (-1,-1), "CENTER"),
        ("VALIGN",      (0,0), (-1,-1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.HexColor("#0d1220"), colors.HexColor("#0a1828")]),
        ("TEXTCOLOR",   (0,1), (-1,-1), TEXT_CLR),
        ("FONTSIZE",    (0,1), (-1,-1), 10),
        ("GRID",        (0,0), (-1,-1), 0.5, GRID_CLR),
        ("TOPPADDING",  (0,0), (-1,-1), 6),
        ("BOTTOMPADDING",(0,0), (-1,-1), 6),
    ]))
    return tbl
