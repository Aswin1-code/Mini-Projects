# ==============================================================================
# WAKEVERIFY — BEHAVIOURAL WAKEFULNESS VERIFICATION SYSTEM
# Smart Alarm Analytics & Performance Monitoring Platform (Streamlit Edition)
# ==============================================================================
# Architecture:
# Data Source (Sim / CSV) -> 18-Point Validation Engine -> Feature Extraction
# -> Session State Cache -> Global Cross-Tab Filtering -> 5-Tab ECU UI
# ==============================================================================

import os
import sys
import io
import random
from datetime import datetime, timedelta, date
from typing import Tuple, Dict, List, Any, Optional

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

# ==============================================================================
# 1. CONFIGURATION & CONSTANTS
# ==============================================================================

APP_NAME = "WakeVerify"
APP_SUBTITLE = "Behavioural Wakefulness Verification System"
APP_DESC = "Smart Alarm Analytics & Embedded Performance Monitoring"
HARDWARE_STACK = "ESP32 • DS3231 RTC • LDR • LED Challenge • HLK-LD2410C 24GHz FMCW Radar"

# Exact Required Primary Schemas
SESSIONS_SCHEMA = [
    "session_id",
    "alarm_set_time",
    "alarm_ring_start_time",
    "alarm_off_time",
    "stage1_start_time",
    "stage1_end_time",
    "pattern_success_count",
    "pattern_failure_count",
    "stage1_pass_count",
    "stage1_fail_count",
    "stage2_start_time",
    "stage2_end_time",
    "stage2_pass_count",
    "stage2_fail_count",
    "stage2_sensor_error_count",
    "stage3_start_time",
    "stage3_end_time",
    "stage3_pass_count",
    "stage3_fail_count",
    "stage3_sensor_error_count",
    "final_status",
    "failure_stage",
    "failure_reason",
]

RADAR_SCHEMA = [
    "session_id",
    "stage_number",
    "window_index",
    "window_start_time",
    "window_end_time",
    "valid_sample_count",
    "movement_sample_count",
    "stationary_sample_count",
    "moving_energy_avg",
    "stationary_energy_avg",
    "moving_energy_max",
    "stationary_energy_max",
    "window_result",
    "sensor_error_count",
]

OPTIONAL_RADAR_ENERGY_COLS = [
    "moving_energy_avg",
    "stationary_energy_avg",
    "moving_energy_max",
    "stationary_energy_max",
]

SESSION_TIME_COLS = [
    "alarm_set_time",
    "alarm_ring_start_time",
    "alarm_off_time",
    "stage1_start_time",
    "stage1_end_time",
    "stage2_start_time",
    "stage2_end_time",
    "stage3_start_time",
    "stage3_end_time",
]

RADAR_TIME_COLS = ["window_start_time", "window_end_time"]

SESSION_NUMERIC_COLS = [
    "pattern_success_count",
    "pattern_failure_count",
    "stage1_pass_count",
    "stage1_fail_count",
    "stage2_pass_count",
    "stage2_fail_count",
    "stage2_sensor_error_count",
    "stage3_pass_count",
    "stage3_fail_count",
    "stage3_sensor_error_count",
]

RADAR_NUMERIC_COLS = [
    "stage_number",
    "window_index",
    "valid_sample_count",
    "movement_sample_count",
    "stationary_sample_count",
    "sensor_error_count",
]

VALID_FINAL_STATUSES = {"SUCCESS", "FAILURE", "TIMEOUT", "ABORTED", "INCOMPLETE"}
VALID_WINDOW_RESULTS = {"PASS", "FAIL", "ERROR", "INCOMPLETE"}
VALID_FAILURE_STAGES = {"", "NONE", "STAGE1", "STAGE2", "STAGE3", "ALARM_RING"}

# Automotive ECU Diagnostics Theme Palette
THEME = {
    "bg_primary": "#090D16",
    "bg_secondary": "#111827",
    "bg_card": "#161F33",
    "bg_card_alt": "#1E293B",
    "border": "#26334D",
    "border_bright": "#3B82F6",
    "text_primary": "#F8FAFC",
    "text_secondary": "#94A3B8",
    "text_muted": "#64748B",
    "electric_blue": "#3B82F6",
    "cyan": "#06B6D4",
    "teal": "#14B8A6",
    "success": "#10B981",
    "warning": "#F59E0B",
    "danger": "#EF4444",
    "purple": "#8B5CF6",
}

STATUS_COLOR_MAP = {
    "SUCCESS": "#16A34A",       # Green
    "PASS": "#16A34A",          # Green
    "FAILURE": "#EF4444",       # Red
    "FAIL": "#EF4444",          # Red
    "ERROR": "#F97316",         # Orange
    "TIMEOUT": "#F97316",       # Orange
    "ABORTED": "#9CA3AF",       # Grey
    "INCOMPLETE": "#9CA3AF",    # Grey
}

# ==============================================================================
# 2. EMBEDDED AUTOMOTIVE ECU CSS STYLING
# ==============================================================================

ECU_CSS = f"""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600;700&display=swap');

    html, body, [class*="css"] {{
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
        background-color: {THEME['bg_primary']};
        color: {THEME['text_primary']};
    }}

    .stApp {{
        background-color: {THEME['bg_primary']};
    }}

    /* Sidebar Styling */
    section[data-testid="stSidebar"] {{
        background-color: {THEME['bg_secondary']} !important;
        border-right: 1px solid {THEME['border']};
    }}

    /* Reduce top padding */
    .block-container {{
        padding-top: 1.5rem !important;
        padding-bottom: 2.5rem !important;
        max-width: 98% !important;
    }}

    /* ECU Header Banner */
    .ecu-header {{
        background: linear-gradient(90deg, {THEME['bg_card']} 0%, {THEME['bg_secondary']} 100%);
        border: 1px solid {THEME['border']};
        border-left: 4px solid {THEME['cyan']};
        border-radius: 8px;
        padding: 14px 20px;
        margin-bottom: 16px;
        display: flex;
        justify-content: space-between;
        align-items: center;
    }}
    .ecu-title {{
        font-size: 1.35rem;
        font-weight: 700;
        letter-spacing: 0.5px;
        color: {THEME['text_primary']};
        margin: 0;
        display: flex;
        align-items: center;
        gap: 10px;
    }}
    .ecu-subtitle {{
        font-size: 0.82rem;
        color: {THEME['cyan']};
        font-family: 'JetBrains Mono', monospace;
        margin-top: 2px;
    }}
    .ecu-badge {{
        background-color: {THEME['bg_card_alt']};
        border: 1px solid {THEME['border']};
        color: {THEME['text_secondary']};
        padding: 5px 12px;
        border-radius: 4px;
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.75rem;
    }}

    /* Custom KPI Card */
    .kpi-card {{
        background-color: {THEME['bg_card']};
        border: 1px solid {THEME['border']};
        border-top: 3px solid {THEME['electric_blue']};
        border-radius: 8px;
        padding: 14px 16px;
        height: 100%;
        transition: border-color 0.2s ease;
    }}
    .kpi-card:hover {{
        border-color: {THEME['cyan']};
    }}
    .kpi-label {{
        font-size: 0.72rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.8px;
        color: {THEME['text_secondary']};
        margin-bottom: 6px;
    }}
    .kpi-value {{
        font-family: 'JetBrains Mono', monospace;
        font-size: 1.55rem;
        font-weight: 700;
        color: {THEME['text_primary']};
        line-height: 1.2;
    }}
    .kpi-sub {{
        font-size: 0.74rem;
        color: {THEME['text_muted']};
        margin-top: 6px;
        font-family: 'JetBrains Mono', monospace;
    }}

    /* Section Headers */
    .section-hdr {{
        font-size: 0.95rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.9px;
        color: {THEME['cyan']};
        border-bottom: 1px solid {THEME['border']};
        padding-bottom: 6px;
        margin-top: 18px;
        margin-bottom: 12px;
        font-family: 'JetBrains Mono', monospace;
    }}

    /* Status Telemetry Box in Sidebar */
    .telemetry-box {{
        background-color: {THEME['bg_card']};
        border: 1px solid {THEME['border']};
        border-radius: 6px;
        padding: 12px;
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.76rem;
        line-height: 1.65;
    }}
    .telemetry-row {{
        display: flex;
        justify-content: space-between;
        border-bottom: 1px dashed {THEME['border']};
        padding: 2px 0;
    }}
    .telemetry-row:last-child {{
        border-bottom: none;
    }}
    .telemetry-key {{
        color: {THEME['text_secondary']};
    }}
    .telemetry-val {{
        color: {THEME['text_primary']};
        font-weight: 600;
    }}

    /* Validation Banners */
    .val-banner-ok {{
        background: rgba(16, 185, 129, 0.12);
        border: 1px solid {THEME['success']};
        border-left: 4px solid {THEME['success']};
        color: #A7F3D0;
        padding: 10px 14px;
        border-radius: 6px;
        font-size: 0.84rem;
        margin-bottom: 10px;
    }}
    .val-banner-warn {{
        background: rgba(245, 158, 11, 0.12);
        border: 1px solid {THEME['warning']};
        border-left: 4px solid {THEME['warning']};
        color: #FDE68A;
        padding: 10px 14px;
        border-radius: 6px;
        font-size: 0.84rem;
        margin-bottom: 10px;
    }}
    .val-banner-err {{
        background: rgba(239, 68, 68, 0.14);
        border: 1px solid {THEME['danger']};
        border-left: 4px solid {THEME['danger']};
        color: #FECACA;
        padding: 10px 14px;
        border-radius: 6px;
        font-size: 0.84rem;
        margin-bottom: 10px;
    }}

    /* Stage Architecture Cards */
    .stage-box {{
        background-color: {THEME['bg_card']};
        border: 1px solid {THEME['border']};
        border-radius: 8px;
        padding: 16px;
        height: 100%;
    }}
    .stage-title {{
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.9rem;
        font-weight: 700;
        color: {THEME['cyan']};
        margin-bottom: 4px;
    }}
    .stage-desc {{
        font-size: 0.78rem;
        color: {THEME['text_secondary']};
        margin-bottom: 12px;
    }}
</style>
"""


# ==============================================================================
# 3. HELPER & UI RENDERING UTILITIES
# ==============================================================================

def render_kpi_card(
    label: str,
    value: str,
    subtext: str = "",
    accent_color: str = THEME["electric_blue"],
) -> str:
    """Generates HTML for an automotive ECU-styled KPI metric card."""
    return f"""
    <div class="kpi-card" style="border-top-color: {accent_color};">
        <div class="kpi-label">{label}</div>
        <div class="kpi-value">{value}</div>
        <div class="kpi-sub">{subtext}</div>
    </div>
    """


def apply_ecu_chart_theme(
    fig: go.Figure, title: str = "", height: int = 340
) -> go.Figure:
    """Applies consistent dark graphite/navy ECU styling to any Plotly figure."""
    fig.update_layout(
        title=dict(
            text=title,
            font=dict(
                family="JetBrains Mono, monospace",
                size=13,
                color=THEME["text_primary"],
            ),
            x=0.01,
            y=0.96,
        ),
        height=height,
        paper_bgcolor=THEME["bg_card"],
        plot_bgcolor=THEME["bg_card"],
        font=dict(family="Inter, sans-serif", size=11, color=THEME["text_secondary"]),
        margin=dict(l=42, r=22, t=46, b=38),
        legend=dict(
            bgcolor="rgba(17, 24, 39, 0.7)",
            bordercolor=THEME["border"],
            borderwidth=1,
            font=dict(size=10, color=THEME["text_primary"]),
        ),
        hovermode="closest",
    )
    fig.update_xaxes(
        showgrid=True,
        gridcolor=THEME["border"],
        zeroline=False,
        linecolor=THEME["border"],
        tickfont=dict(size=10, color=THEME["text_secondary"]),
    )
    fig.update_yaxes(
        showgrid=True,
        gridcolor=THEME["border"],
        zeroline=False,
        linecolor=THEME["border"],
        tickfont=dict(size=10, color=THEME["text_secondary"]),
    )
    return fig


def safe_div(num: float, den: float, default: float = np.nan) -> float:
    """Performs safe scalar division handling zero or NaN denominators."""
    if pd.isna(num) or pd.isna(den) or den == 0:
        return default
    return float(num) / float(den)


def fmt_seconds(sec: float) -> str:
    """Formats seconds into a readable engineering string (s or m:ss)."""
    if pd.isna(sec):
        return "N/A"
    sec = float(sec)
    if sec < 90:
        return f"{sec:.1f} s"
    mins = int(sec // 60)
    rem = sec % 60
    return f"{mins}m {rem:04.1f}s ({sec:.0f}s)"


# ==============================================================================
# 4. REALISTIC EMBEDDED SIMULATION ENGINE (MODE 1)
# ==============================================================================

def generate_simulated_datasets(
    num_sessions: int,
    start_date: date,
    end_date: date,
    seed: int,
    target_success_rate: float,
    include_sensor_errors: bool,
    include_incomplete: bool,
    include_failures: bool,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    Generates logically consistent ESP32 sessions.csv and radar_windows.csv datasets.
    Strictly respects sequential stage timestamps, window bounds, and sample counts.
    """
    rng = random.Random(seed)
    np_rng = np.random.default_rng(seed)

    total_days = max(1, (end_date - start_date).days + 1)
    sessions_rows = []
    radar_rows = []

    for idx in range(num_sessions):
        session_id = f"WV_{start_date.strftime('%Y%m')}_{idx + 1:03d}"
        day_offset = int((idx * total_days) // max(1, num_sessions))
        curr_date = start_date + timedelta(days=day_offset)

        # Typical morning alarm between 05:30 and 07:30
        alarm_hour = rng.choice([5, 6, 6, 6, 7])
        alarm_min = rng.choice([0, 15, 30, 45])
        alarm_set_dt = datetime(
            curr_date.year, curr_date.month, curr_date.day, alarm_hour, alarm_min, 0
        )

        # DS3231 RTC triggers within 0-2 seconds of scheduled set time
        alarm_ring_dt = alarm_set_dt + timedelta(seconds=rng.randint(0, 2))
        resp_delay = rng.randint(4, 48)
        alarm_off_dt = alarm_ring_dt + timedelta(seconds=resp_delay)

        # Decide overall session fate
        roll = rng.random()
        eff_success_prob = target_success_rate / 100.0

        if not include_failures and not include_incomplete:
            chosen_fate = "SUCCESS"
        else:
            if roll < eff_success_prob:
                chosen_fate = "SUCCESS"
            else:
                fail_pool = []
                if include_failures:
                    fail_pool.extend(["FAIL_S1", "FAIL_S2", "FAIL_S3", "TIMEOUT_S1", "TIMEOUT_S2"])
                if include_incomplete:
                    fail_pool.extend(["ABORTED_S2", "INCOMPLETE_S3"])
                if not fail_pool:
                    chosen_fate = "SUCCESS"
                else:
                    chosen_fate = rng.choice(fail_pool)

        # ---------------- STAGE 1: LDR + LED Memory Challenge ----------------
        s1_start_dt = alarm_off_dt + timedelta(seconds=rng.randint(1, 3))
        s1_dur = rng.randint(18, 65)
        s1_end_dt = s1_start_dt + timedelta(seconds=s1_dur)

        if chosen_fate in ("FAIL_S1", "TIMEOUT_S1"):
            pat_succ = rng.randint(0, 2)
            pat_fail = rng.randint(3, 5)
            s1_pass, s1_fail = 0, 1
            final_status = "TIMEOUT" if chosen_fate == "TIMEOUT_S1" else "FAILURE"
            failure_stage = "STAGE1"
            failure_reason = (
                "S1_MEMORY_CHALLENGE_TIMEOUT"
                if chosen_fate == "TIMEOUT_S1"
                else rng.choice(["LED_PATTERN_MISMATCH_LIMIT", "AMBIENT_LIGHT_LDR_THRESHOLD_FAIL"])
            )
            sessions_rows.append(
                [
                    session_id,
                    alarm_set_dt.strftime("%Y-%m-%d %H:%M:%S"),
                    alarm_ring_dt.strftime("%Y-%m-%d %H:%M:%S"),
                    alarm_off_dt.strftime("%Y-%m-%d %H:%M:%S"),
                    s1_start_dt.strftime("%Y-%m-%d %H:%M:%S"),
                    s1_end_dt.strftime("%Y-%m-%d %H:%M:%S"),
                    pat_succ,
                    pat_fail,
                    s1_pass,
                    s1_fail,
                    "",
                    "",
                    0,
                    0,
                    0,
                    "",
                    "",
                    0,
                    0,
                    0,
                    final_status,
                    failure_stage,
                    failure_reason,
                ]
            )
            continue

        # Stage 1 Passed
        pat_succ = rng.randint(3, 5)
        pat_fail = rng.randint(0, 2)
        s1_pass, s1_fail = 1, 0

        # ---------------- STAGE 2: Short Radar Verification Windows ----------------
        s2_start_dt = s1_end_dt + timedelta(seconds=rng.randint(1, 3))
        num_s2_windows = rng.randint(3, 5)
        s2_win_dur = rng.randint(15, 25)

        s2_pass_cnt = 0
        s2_fail_cnt = 0
        s2_err_cnt = 0
        curr_win_start = s2_start_dt

        for w_idx in range(1, num_s2_windows + 1):
            curr_win_end = curr_win_start + timedelta(seconds=s2_win_dur)
            valid_samples = s2_win_dur * 10  # 10 Hz radar sampling

            win_err = 0
            if include_sensor_errors and rng.random() < 0.08:
                win_err = rng.randint(1, 4)
            s2_err_cnt += win_err

            # Determine window outcome
            if chosen_fate in ("FAIL_S2", "TIMEOUT_S2") and w_idx >= num_s2_windows - 1:
                win_res = "FAIL"
                s2_fail_cnt += 1
                mov_samples = int(valid_samples * rng.uniform(0.02, 0.18))
            elif chosen_fate == "ABORTED_S2" and w_idx == num_s2_windows:
                win_res = "INCOMPLETE"
                mov_samples = int(valid_samples * rng.uniform(0.05, 0.25))
            else:
                if rng.random() < 0.88:
                    win_res = "PASS"
                    s2_pass_cnt += 1
                    mov_samples = int(valid_samples * rng.uniform(0.35, 0.78))
                else:
                    win_res = "FAIL"
                    s2_fail_cnt += 1
                    mov_samples = int(valid_samples * rng.uniform(0.10, 0.28))

            stat_samples = max(0, valid_samples - mov_samples)
            mov_e_avg = round(float(np_rng.uniform(28.0, 82.0) if win_res == "PASS" else np_rng.uniform(8.0, 26.0)), 2)
            stat_e_avg = round(float(np_rng.uniform(15.0, 48.0)), 2)
            mov_e_max = round(min(100.0, mov_e_avg + float(np_rng.uniform(10.0, 25.0))), 2)
            stat_e_max = round(min(100.0, stat_e_avg + float(np_rng.uniform(8.0, 22.0))), 2)

            radar_rows.append(
                [
                    session_id,
                    2,
                    w_idx,
                    curr_win_start.strftime("%Y-%m-%d %H:%M:%S"),
                    curr_win_end.strftime("%Y-%m-%d %H:%M:%S"),
                    valid_samples,
                    mov_samples,
                    stat_samples,
                    mov_e_avg,
                    stat_e_avg,
                    mov_e_max,
                    stat_e_max,
                    win_res,
                    win_err,
                ]
            )
            curr_win_start = curr_win_end + timedelta(seconds=1)

        s2_end_dt = curr_win_end

        if chosen_fate in ("FAIL_S2", "TIMEOUT_S2", "ABORTED_S2"):
            if chosen_fate == "ABORTED_S2":
                final_status = "ABORTED"
                failure_reason = "USER_MANUAL_ABORT_S2"
            elif chosen_fate == "TIMEOUT_S2":
                final_status = "TIMEOUT"
                failure_reason = "S2_EVALUATION_WINDOW_TIMEOUT"
            else:
                final_status = "FAILURE"
                failure_reason = (
                    "LD2410C_UART_FRAME_ERR"
                    if (include_sensor_errors and s2_err_cnt > 2)
                    else "INSUFFICIENT_S2_ACTIVITY_QUOTA"
                )
            failure_stage = "STAGE2"
            sessions_rows.append(
                [
                    session_id,
                    alarm_set_dt.strftime("%Y-%m-%d %H:%M:%S"),
                    alarm_ring_dt.strftime("%Y-%m-%d %H:%M:%S"),
                    alarm_off_dt.strftime("%Y-%m-%d %H:%M:%S"),
                    s1_start_dt.strftime("%Y-%m-%d %H:%M:%S"),
                    s1_end_dt.strftime("%Y-%m-%d %H:%M:%S"),
                    pat_succ,
                    pat_fail,
                    s1_pass,
                    s1_fail,
                    s2_start_dt.strftime("%Y-%m-%d %H:%M:%S"),
                    s2_end_dt.strftime("%Y-%m-%d %H:%M:%S"),
                    s2_pass_cnt,
                    s2_fail_cnt,
                    s2_err_cnt,
                    "",
                    "",
                    0,
                    0,
                    0,
                    final_status,
                    failure_stage,
                    failure_reason,
                ]
            )
            continue

        # ---------------- STAGE 3: Extended Radar Verification ----------------
        s3_start_dt = s2_end_dt + timedelta(seconds=rng.randint(1, 3))
        num_s3_windows = rng.randint(5, 8)
        s3_win_dur = rng.randint(35, 55)  # Longer duration than Stage 2

        s3_pass_cnt = 0
        s3_fail_cnt = 0
        s3_err_cnt = 0
        curr_win_start = s3_start_dt

        for w_idx in range(1, num_s3_windows + 1):
            curr_win_end = curr_win_start + timedelta(seconds=s3_win_dur)
            valid_samples = s3_win_dur * 10

            win_err = 0
            if include_sensor_errors and rng.random() < 0.07:
                win_err = rng.randint(1, 3)
            s3_err_cnt += win_err

            if chosen_fate == "FAIL_S3" and w_idx >= num_s3_windows - 2:
                win_res = "FAIL"
                s3_fail_cnt += 1
                mov_samples = int(valid_samples * rng.uniform(0.03, 0.16))
            elif chosen_fate == "INCOMPLETE_S3" and w_idx == num_s3_windows:
                win_res = "INCOMPLETE"
                mov_samples = int(valid_samples * rng.uniform(0.10, 0.30))
            else:
                if rng.random() < 0.90:
                    win_res = "PASS"
                    s3_pass_cnt += 1
                    mov_samples = int(valid_samples * rng.uniform(0.28, 0.68))
                else:
                    win_res = "FAIL"
                    s3_fail_cnt += 1
                    mov_samples = int(valid_samples * rng.uniform(0.08, 0.22))

            stat_samples = max(0, valid_samples - mov_samples)
            mov_e_avg = round(float(np_rng.uniform(24.0, 74.0) if win_res == "PASS" else np_rng.uniform(6.0, 22.0)), 2)
            stat_e_avg = round(float(np_rng.uniform(18.0, 52.0)), 2)
            mov_e_max = round(min(100.0, mov_e_avg + float(np_rng.uniform(12.0, 26.0))), 2)
            stat_e_max = round(min(100.0, stat_e_avg + float(np_rng.uniform(10.0, 24.0))), 2)

            radar_rows.append(
                [
                    session_id,
                    3,
                    w_idx,
                    curr_win_start.strftime("%Y-%m-%d %H:%M:%S"),
                    curr_win_end.strftime("%Y-%m-%d %H:%M:%S"),
                    valid_samples,
                    mov_samples,
                    stat_samples,
                    mov_e_avg,
                    stat_e_avg,
                    mov_e_max,
                    stat_e_max,
                    win_res,
                    win_err,
                ]
            )
            curr_win_start = curr_win_end + timedelta(seconds=1)

        s3_end_dt = curr_win_end

        if chosen_fate == "FAIL_S3":
            final_status = "FAILURE"
            failure_stage = "STAGE3"
            failure_reason = (
                "LD2410C_EXTENDED_DROP_ERR"
                if (include_sensor_errors and s3_err_cnt > 2)
                else "STAGE3_SUSTAINED_WAKE_FAIL"
            )
        elif chosen_fate == "INCOMPLETE_S3":
            final_status = "ABORTED"
            failure_stage = "STAGE3"
            failure_reason = "POWER_OR_SESSION_INTERRUPTED_S3"
        else:
            final_status = "SUCCESS"
            failure_stage = ""
            failure_reason = ""

        sessions_rows.append(
            [
                session_id,
                alarm_set_dt.strftime("%Y-%m-%d %H:%M:%S"),
                alarm_ring_dt.strftime("%Y-%m-%d %H:%M:%S"),
                alarm_off_dt.strftime("%Y-%m-%d %H:%M:%S"),
                s1_start_dt.strftime("%Y-%m-%d %H:%M:%S"),
                s1_end_dt.strftime("%Y-%m-%d %H:%M:%S"),
                pat_succ,
                pat_fail,
                s1_pass,
                s1_fail,
                s2_start_dt.strftime("%Y-%m-%d %H:%M:%S"),
                s2_end_dt.strftime("%Y-%m-%d %H:%M:%S"),
                s2_pass_cnt,
                s2_fail_cnt,
                s2_err_cnt,
                s3_start_dt.strftime("%Y-%m-%d %H:%M:%S"),
                s3_end_dt.strftime("%Y-%m-%d %H:%M:%S"),
                s3_pass_cnt,
                s3_fail_cnt,
                s3_err_cnt,
                final_status,
                failure_stage,
                failure_reason,
            ]
        )

    df_sessions = pd.DataFrame(sessions_rows, columns=SESSIONS_SCHEMA)
    df_radar = pd.DataFrame(radar_rows, columns=RADAR_SCHEMA)
    return df_sessions, df_radar


# ==============================================================================
# 5. ROBUST 18-POINT CSV VALIDATION ENGINE
# ==============================================================================

def validate_datasets(
    df_sessions_raw: Optional[pd.DataFrame],
    df_radar_raw: Optional[pd.DataFrame],
) -> Dict[str, Any]:
    """
    Performs the 18 required integrity checks on sessions and radar datasets.
    Does not silently mutate the original uploaded dataframes.
    Returns a structured validation report plus cleaned copies for feature extraction.
    """
    report: Dict[str, Any] = {
        "fatal_errors": [],
        "warnings": [],
        "checks_passed": [],
        "metrics": {
            "total_sessions_raw": 0,
            "valid_sessions_count": 0,
            "invalid_sessions_count": 0,
            "duplicate_session_ids": 0,
            "total_radar_raw": 0,
            "valid_radar_count": 0,
            "invalid_radar_count": 0,
            "duplicate_radar_records": 0,
            "unmatched_radar_records": 0,
            "invalid_timestamps_count": 0,
            "invalid_stage_numbers": 0,
            "sensor_error_records": 0,
            "missing_optional_energy_cols": [],
        },
        "excluded_records": [],
        "has_energy_columns": True,
        "is_valid_to_proceed": False,
        "clean_sessions": pd.DataFrame(),
        "clean_radar": pd.DataFrame(),
    }

    # Check 1 & 2: Both datasets exist and are non-empty
    if df_sessions_raw is None or df_radar_raw is None:
        report["fatal_errors"].append("Both sessions.csv and radar_windows.csv must be provided.")
        return report

    if df_sessions_raw.empty:
        report["fatal_errors"].append("sessions.csv contains 0 rows.")
        return report

    df_s = df_sessions_raw.copy()
    df_r = df_radar_raw.copy()

    # Check 4: Consistent column normalization
    df_s.columns = [str(c).strip().lower() for c in df_s.columns]
    df_r.columns = [str(c).strip().lower() for c in df_r.columns]

    report["metrics"]["total_sessions_raw"] = len(df_s)
    report["metrics"]["total_radar_raw"] = len(df_r)

    # Check 3: Required columns present
    missing_s_cols = [c for c in SESSIONS_SCHEMA if c not in df_s.columns]
    required_r_base = [c for c in RADAR_SCHEMA if c not in OPTIONAL_RADAR_ENERGY_COLS]
    missing_r_cols = [c for c in required_r_base if c not in df_r.columns]

    if missing_s_cols:
        report["fatal_errors"].append(f"sessions.csv missing required columns: {', '.join(missing_s_cols)}")
    if missing_r_cols:
        report["fatal_errors"].append(f"radar_windows.csv missing required columns: {', '.join(missing_r_cols)}")

    if report["fatal_errors"]:
        return report

    report["checks_passed"].append("Required primary schemas verified for sessions.csv and radar_windows.csv.")

    # Check 17: Optional radar energy columns check
    missing_energy = [c for c in OPTIONAL_RADAR_ENERGY_COLS if c not in df_r.columns]
    if missing_energy:
        report["has_energy_columns"] = False
        report["metrics"]["missing_optional_energy_cols"] = missing_energy
        report["warnings"].append(
            f"Optional radar energy columns absent ({', '.join(missing_energy)}). Energy charts will be gracefully omitted."
        )
    else:
        # Check if all values in energy columns are NaN
        if df_r[OPTIONAL_RADAR_ENERGY_COLS].isna().all().all():
            report["has_energy_columns"] = False
            report["warnings"].append("Radar energy columns are present but contain only empty/NaN values.")

    # Check 7: Session IDs uniqueness and presence
    df_s["session_id"] = df_s["session_id"].astype(str).str.strip()
    empty_sid_mask = df_s["session_id"].isin(["", "nan", "None"])
    if empty_sid_mask.any():
        cnt = int(empty_sid_mask.sum())
        report["warnings"].append(f"Excluded {cnt} session row(s) with missing session_id.")
        for idx in df_s[empty_sid_mask].index:
            report["excluded_records"].append(
                {"dataset": "sessions.csv", "row_index": int(idx), "id": "MISSING", "reason": "Empty session_id"}
            )
        df_s = df_s[~empty_sid_mask].copy()

    dup_sid_mask = df_s.duplicated(subset=["session_id"], keep="first")
    dup_sid_cnt = int(dup_sid_mask.sum())
    report["metrics"]["duplicate_session_ids"] = dup_sid_cnt
    if dup_sid_cnt > 0:
        report["warnings"].append(f"Detected and excluded {dup_sid_cnt} duplicate session_id record(s) in sessions.csv.")
        for idx, row in df_s[dup_sid_mask].iterrows():
            report["excluded_records"].append(
                {
                    "dataset": "sessions.csv",
                    "row_index": int(idx),
                    "id": row["session_id"],
                    "reason": "Duplicate session_id",
                }
            )
        df_s = df_s[~dup_sid_mask].copy()
    else:
        report["checks_passed"].append("All session_id values in sessions.csv are unique.")

    # Check 5 (Sessions): Parse timestamps robustly
    invalid_ts_cnt = 0
    for col in SESSION_TIME_COLS:
        raw_non_empty = df_s[col].notna() & (df_s[col].astype(str).str.strip() != "")
        parsed = pd.to_datetime(df_s[col], errors="coerce")
        failed_parse = raw_non_empty & parsed.isna()
        invalid_ts_cnt += int(failed_parse.sum())
        df_s[col] = parsed

    # Essential timestamps check (alarm_set_time, alarm_ring_start_time, alarm_off_time, stage1_start_time)
    essential_ts_missing = (
        df_s["alarm_ring_start_time"].isna()
        | df_s["alarm_off_time"].isna()
        | df_s["stage1_start_time"].isna()
    )
    if essential_ts_missing.any():
        bad_cnt = int(essential_ts_missing.sum())
        report["warnings"].append(
            f"Excluded {bad_cnt} session(s) missing essential alarm/Stage 1 start timestamps."
        )
        for idx, row in df_s[essential_ts_missing].iterrows():
            report["excluded_records"].append(
                {
                    "dataset": "sessions.csv",
                    "row_index": int(idx),
                    "id": row["session_id"],
                    "reason": "Missing/invalid essential alarm or Stage 1 timestamp",
                }
            )
        df_s = df_s[~essential_ts_missing].copy()

    # Check 6 & 12 (Sessions): Numeric columns & non-negative counts
    for col in SESSION_NUMERIC_COLS:
        df_s[col] = pd.to_numeric(df_s[col], errors="coerce")
        neg_mask = df_s[col] < 0
        if neg_mask.any():
            report["warnings"].append(f"Found {int(neg_mask.sum())} negative value(s) in {col}; set to NaN.")
            df_s.loc[neg_mask, col] = np.nan

    # Check 15: Normalize final_status
    df_s["final_status"] = df_s["final_status"].astype(str).str.strip().str.upper()
    unrec_status = ~df_s["final_status"].isin(VALID_FINAL_STATUSES)
    if unrec_status.any():
        report["warnings"].append(
            f"{int(unrec_status.sum())} session(s) had unrecognized final_status values."
        )

    df_s["failure_stage"] = df_s["failure_stage"].fillna("").astype(str).str.strip().str.upper()
    df_s["failure_reason"] = df_s["failure_reason"].fillna("").astype(str).str.strip()

    # Check 11 (Sessions): Positive durations check
    neg_s1_dur = (df_s["stage1_end_time"] - df_s["stage1_start_time"]).dt.total_seconds() < 0
    neg_resp_dur = (df_s["alarm_off_time"] - df_s["alarm_ring_start_time"]).dt.total_seconds() < 0
    bad_dur_mask = neg_s1_dur.fillna(False) | neg_resp_dur.fillna(False)
    if bad_dur_mask.any():
        cnt = int(bad_dur_mask.sum())
        report["warnings"].append(f"Excluded {cnt} session(s) with negative response delay or Stage 1 duration.")
        for idx, row in df_s[bad_dur_mask].iterrows():
            report["excluded_records"].append(
                {
                    "dataset": "sessions.csv",
                    "row_index": int(idx),
                    "id": row["session_id"],
                    "reason": "Negative timestamp duration (end < start)",
                }
            )
        df_s = df_s[~bad_dur_mask].copy()

    if df_s.empty:
        report["fatal_errors"].append("Zero valid sessions remain after validation checks.")
        return report

    valid_session_ids = set(df_s["session_id"].unique())

    # ---------------- RADAR WINDOWS VALIDATION ----------------
    df_r["session_id"] = df_r["session_id"].astype(str).str.strip()

    # Check 16: Duplicate radar records (session_id, stage_number, window_index)
    dup_r_mask = df_r.duplicated(subset=["session_id", "stage_number", "window_index"], keep="first")
    dup_r_cnt = int(dup_r_mask.sum())
    report["metrics"]["duplicate_radar_records"] = dup_r_cnt
    if dup_r_cnt > 0:
        report["warnings"].append(f"Excluded {dup_r_cnt} duplicate radar window record(s).")
        for idx, row in df_r[dup_r_mask].iterrows():
            report["excluded_records"].append(
                {
                    "dataset": "radar_windows.csv",
                    "row_index": int(idx),
                    "id": f"{row['session_id']}_S{row['stage_number']}_W{row['window_index']}",
                    "reason": "Duplicate (session_id, stage_number, window_index)",
                }
            )
        df_r = df_r[~dup_r_mask].copy()

    # Check 8: Radar records reference valid session IDs
    unmatched_mask = ~df_r["session_id"].isin(valid_session_ids)
    unmatched_cnt = int(unmatched_mask.sum())
    report["metrics"]["unmatched_radar_records"] = unmatched_cnt
    if unmatched_cnt > 0:
        report["warnings"].append(
            f"Excluded {unmatched_cnt} orphan radar window(s) referencing non-existent session_id."
        )
        for idx, row in df_r[unmatched_mask].iterrows():
            report["excluded_records"].append(
                {
                    "dataset": "radar_windows.csv",
                    "row_index": int(idx),
                    "id": row["session_id"],
                    "reason": "Unmatched session_id not present in sessions.csv",
                }
            )
        df_r = df_r[~unmatched_mask].copy()
    else:
        report["checks_passed"].append("All radar evaluation windows map to valid session_id records.")

    # Check 5 (Radar): Parse radar timestamps
    for col in RADAR_TIME_COLS:
        raw_non_empty = df_r[col].notna() & (df_r[col].astype(str).str.strip() != "")
        parsed = pd.to_datetime(df_r[col], errors="coerce")
        invalid_ts_cnt += int((raw_non_empty & parsed.isna()).sum())
        df_r[col] = parsed

    report["metrics"]["invalid_timestamps_count"] = invalid_ts_cnt
    if invalid_ts_cnt > 0:
        report["warnings"].append(f"Found {invalid_ts_cnt} malformed timestamp value(s) coerced to NaT.")

    # Check 6, 9, 10, 12: Radar numeric values, stage numbers (2 or 3), window indices (>0), sample counts (>=0)
    for col in RADAR_NUMERIC_COLS:
        df_r[col] = pd.to_numeric(df_r[col], errors="coerce")

    if report["has_energy_columns"]:
        for col in OPTIONAL_RADAR_ENERGY_COLS:
            df_r[col] = pd.to_numeric(df_r[col], errors="coerce")

    invalid_stage_mask = ~df_r["stage_number"].isin([2, 3])
    invalid_stage_cnt = int(invalid_stage_mask.sum())
    report["metrics"]["invalid_stage_numbers"] = invalid_stage_cnt
    if invalid_stage_cnt > 0:
        report["warnings"].append(f"Excluded {invalid_stage_cnt} radar record(s) with invalid stage_number (expected 2 or 3).")
        for idx, row in df_r[invalid_stage_mask].iterrows():
            report["excluded_records"].append(
                {
                    "dataset": "radar_windows.csv",
                    "row_index": int(idx),
                    "id": row["session_id"],
                    "reason": f"Invalid stage_number: {row['stage_number']}",
                }
            )
        df_r = df_r[~invalid_stage_mask].copy()

    # Check 11 & 12 (Radar): Positive window duration and non-negative sample counts
    win_dur = (df_r["window_end_time"] - df_r["window_start_time"]).dt.total_seconds()
    bad_r_mask = (
        win_dur.isna()
        | (win_dur <= 0)
        | (df_r["valid_sample_count"] < 0)
        | (df_r["movement_sample_count"] < 0)
        | (df_r["stationary_sample_count"] < 0)
        | (df_r["window_index"] < 1)
    )
    if bad_r_mask.any():
        cnt = int(bad_r_mask.sum())
        report["warnings"].append(f"Excluded {cnt} radar window(s) with non-positive duration or negative sample counts.")
        for idx, row in df_r[bad_r_mask].iterrows():
            report["excluded_records"].append(
                {
                    "dataset": "radar_windows.csv",
                    "row_index": int(idx),
                    "id": f"{row['session_id']}_W{row['window_index']}",
                    "reason": "Non-positive window duration or negative sample counts",
                }
            )
        df_r = df_r[~bad_r_mask].copy()

    # Check 13: Activity sample count consistency check
    exceed_mask = (df_r["movement_sample_count"] + df_r["stationary_sample_count"]) > df_r["valid_sample_count"]
    if exceed_mask.any():
        report["warnings"].append(
            f"{int(exceed_mask.sum())} radar window(s) have (movement + stationary) > valid_sample_count (non-exclusive firmware classification noted)."
        )

    # Check 14: Normalize PASS/FAIL window_result
    df_r["window_result"] = df_r["window_result"].astype(str).str.strip().str.upper()

    # Sensor errors count metric
    s_err_rec = int(
        ((df_s["stage2_sensor_error_count"].fillna(0) + df_s["stage3_sensor_error_count"].fillna(0)) > 0).sum()
        + (df_r["sensor_error_count"].fillna(0) > 0).sum()
    )
    report["metrics"]["sensor_error_records"] = s_err_rec

    report["metrics"]["valid_sessions_count"] = len(df_s)
    report["metrics"]["invalid_sessions_count"] = report["metrics"]["total_sessions_raw"] - len(df_s)
    report["metrics"]["valid_radar_count"] = len(df_r)
    report["metrics"]["invalid_radar_count"] = report["metrics"]["total_radar_raw"] - len(df_r)

    report["clean_sessions"] = df_s.reset_index(drop=True)
    report["clean_radar"] = df_r.reset_index(drop=True)
    report["is_valid_to_proceed"] = True
    report["checks_passed"].append(
        f"Validation complete: {len(df_s)} valid sessions and {len(df_r)} valid radar windows ready for feature extraction."
    )
    return report


# ==============================================================================
# 6. DATA PROCESSING & DERIVED FEATURE EXTRACTION PIPELINE
# ==============================================================================

def extract_features(
    df_s_clean: pd.DataFrame, df_r_clean: pd.DataFrame
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    Calculates all session-level and radar-window derived features once per analysis run.
    Respects safe division rules and preserves missing values without silent zeroing.
    """
    df_s = df_s_clean.copy()
    df_r = df_r_clean.copy()

    # --- 1. Session-Level Derived Features ---
    # Alarm Response Delay = alarm_off_time - alarm_ring_start_time
    df_s["alarm_response_delay_sec"] = (
        df_s["alarm_off_time"] - df_s["alarm_ring_start_time"]
    ).dt.total_seconds()

    # Stage Durations = stageX_end_time - stageX_start_time
    df_s["stage1_duration_sec"] = (
        df_s["stage1_end_time"] - df_s["stage1_start_time"]
    ).dt.total_seconds()
    df_s["stage2_duration_sec"] = (
        df_s["stage2_end_time"] - df_s["stage2_start_time"]
    ).dt.total_seconds()
    df_s["stage3_duration_sec"] = (
        df_s["stage3_end_time"] - df_s["stage3_start_time"]
    ).dt.total_seconds()

    # Verification completion time is the latest stage end timestamp recorded
    df_s["verification_end_time"] = df_s[
        ["stage1_end_time", "stage2_end_time", "stage3_end_time"]
    ].max(axis=1)

    # Verification Duration = verification_completion_time - stage1_start_time
    df_s["verification_duration_sec"] = (
        df_s["verification_end_time"] - df_s["stage1_start_time"]
    ).dt.total_seconds()

    # Pattern Success & Failure Percentages (safe division)
    total_pat_attempts = df_s["pattern_success_count"] + df_s["pattern_failure_count"]
    df_s["pattern_success_pct"] = np.where(
        total_pat_attempts > 0,
        (df_s["pattern_success_count"] / total_pat_attempts) * 100.0,
        np.nan,
    )
    df_s["pattern_failure_pct"] = np.where(
        total_pat_attempts > 0,
        (df_s["pattern_failure_count"] / total_pat_attempts) * 100.0,
        np.nan,
    )

    # Stage-wise Evaluation Success Percentages per session
    s1_elig = df_s["stage1_pass_count"] + df_s["stage1_fail_count"]
    df_s["stage1_success_pct"] = np.where(
        s1_elig > 0, (df_s["stage1_pass_count"] / s1_elig) * 100.0, np.nan
    )

    s2_elig = df_s["stage2_pass_count"] + df_s["stage2_fail_count"]
    df_s["stage2_success_pct"] = np.where(
        s2_elig > 0, (df_s["stage2_pass_count"] / s2_elig) * 100.0, np.nan
    )

    s3_elig = df_s["stage3_pass_count"] + df_s["stage3_fail_count"]
    df_s["stage3_success_pct"] = np.where(
        s3_elig > 0, (df_s["stage3_pass_count"] / s3_elig) * 100.0, np.nan
    )

    # Total sensor errors per session
    df_s["total_sensor_errors"] = df_s["stage2_sensor_error_count"].fillna(0) + df_s[
        "stage3_sensor_error_count"
    ].fillna(0)
    df_s["has_sensor_error"] = df_s["total_sensor_errors"] > 0

    # Session Date for trend grouping and display-only graph labels.
    # This does NOT alter the uploaded CSV/input schema or session_id values.
    df_s["session_date"] = df_s["alarm_set_time"].dt.date
    df_s["session_display_label"] = (
        df_s["alarm_set_time"].dt.strftime("%d-%b-%Y").fillna("Unknown Date")
        + " | "
        + df_s["session_id"].astype(str)
    )

    # --- 2. Radar-Window Derived Features ---
    if not df_r.empty:
        df_r["window_duration_sec"] = (
            df_r["window_end_time"] - df_r["window_start_time"]
        ).dt.total_seconds()

        # Safe denominator: valid_sample_count > 0
        valid_den = df_r["valid_sample_count"]
        df_r["movement_pct"] = np.where(
            valid_den > 0,
            (df_r["movement_sample_count"] / valid_den) * 100.0,
            np.nan,
        )
        df_r["stationary_pct"] = np.where(
            valid_den > 0,
            (df_r["stationary_sample_count"] / valid_den) * 100.0,
            np.nan,
        )
        df_r["sensor_error_rate_pct"] = np.where(
            valid_den > 0,
            (df_r["sensor_error_count"] / valid_den) * 100.0,
            np.nan,
        )
        df_r["has_sensor_error"] = df_r["sensor_error_count"].fillna(0) > 0
        df_r["stage_label"] = df_r["stage_number"].map(
            {2: "Stage 2 (Short Radar)", 3: "Stage 3 (Extended Radar)"}
        )

        # Aggregate session-wise radar summaries back onto df_s
        r_agg = (
            df_r.groupby("session_id", as_index=False)
            .agg(
                radar_windows_count=("window_index", "count"),
                avg_movement_pct=("movement_pct", "mean"),
                avg_stationary_pct=("stationary_pct", "mean"),
            )
        )
        df_s = df_s.merge(r_agg, on="session_id", how="left")
        df_s["radar_windows_count"] = df_s["radar_windows_count"].fillna(0).astype(int)
        label_lookup = df_s.set_index("session_id")["session_display_label"]
        df_r["session_display_label"] = df_r["session_id"].map(label_lookup)
    else:
        df_s["radar_windows_count"] = 0
        df_s["avg_movement_pct"] = np.nan
        df_s["avg_stationary_pct"] = np.nan
        df_r["session_display_label"] = pd.Series(dtype="object")

    return df_s, df_r


# ==============================================================================
# 7. STATE MANAGEMENT & FILTERING LOGIC
# ==============================================================================

def init_session_state() -> None:
    """Initializes persistent Streamlit session state keys."""
    defaults = {
        "analysis_ready": False,
        "data_source_label": "Not Loaded",
        "uploaded_filenames": [],
        "last_analysis_time": "Never",
        "raw_sessions": None,
        "raw_radar": None,
        "processed_sessions": None,
        "processed_radar": None,
        "validation_report": None,
        "sim_params": {
            "num_sessions": 35,
            "start_date": date.today() - timedelta(days=14),
            "end_date": date.today(),
            "seed": 42,
            "success_rate": 78,
            "inc_errors": True,
            "inc_incomplete": True,
            "inc_failures": True,
        },
        "inspected_session_id": None,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


def run_pipeline_from_source(
    source_label: str,
    df_s_raw: pd.DataFrame,
    df_r_raw: pd.DataFrame,
    filenames: List[str],
) -> None:
    """Executes Validation -> Feature Extraction -> State Storage."""
    val_rep = validate_datasets(df_s_raw, df_r_raw)
    st.session_state["validation_report"] = val_rep
    st.session_state["raw_sessions"] = df_s_raw
    st.session_state["raw_radar"] = df_r_raw
    st.session_state["data_source_label"] = source_label
    st.session_state["uploaded_filenames"] = filenames

    if val_rep["is_valid_to_proceed"]:
        proc_s, proc_r = extract_features(
            val_rep["clean_sessions"], val_rep["clean_radar"]
        )
        st.session_state["processed_sessions"] = proc_s
        st.session_state["processed_radar"] = proc_r
        st.session_state["analysis_ready"] = True
        st.session_state["last_analysis_time"] = datetime.now().strftime(
            "%Y-%m-%d %H:%M:%S"
        )
        if not proc_s.empty:
            st.session_state["inspected_session_id"] = proc_s["session_id"].iloc[-1]
    else:
        st.session_state["analysis_ready"] = False
        st.session_state["processed_sessions"] = None
        st.session_state["processed_radar"] = None


def apply_global_filters(
    df_s: pd.DataFrame,
    df_r: pd.DataFrame,
    f_dates: Tuple[date, date],
    f_sessions: List[str],
    f_statuses: List[str],
    f_stages: List[int],
    f_win_results: List[str],
    f_sensor_status: str,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Filters already-processed DataFrames without recalculating features."""
    fs = df_s.copy()

    if len(f_dates) == 2:
        d_start, d_end = f_dates
        fs = fs[(fs["session_date"] >= d_start) & (fs["session_date"] <= d_end)]

    if f_sessions:
        fs = fs[fs["session_id"].isin(f_sessions)]

    if f_statuses:
        fs = fs[fs["final_status"].isin(f_statuses)]

    if f_sensor_status == "Zero Sensor Errors Only":
        fs = fs[~fs["has_sensor_error"]]
    elif f_sensor_status == "With Sensor Errors Only":
        fs = fs[fs["has_sensor_error"]]

    fr = df_r[df_r["session_id"].isin(fs["session_id"])].copy()

    if not fr.empty:
        if f_stages:
            fr = fr[fr["stage_number"].isin(f_stages)]
        if f_win_results:
            fr = fr[fr["window_result"].isin(f_win_results)]
        if f_sensor_status == "Zero Sensor Errors Only":
            fr = fr[~fr["has_sensor_error"]]
        elif f_sensor_status == "With Sensor Errors Only":
            fr = fr[fr["has_sensor_error"]]

    return fs, fr


# ==============================================================================
# 8. TAB RENDERING MODULES
# ==============================================================================

def render_tab_overview(df_s: pd.DataFrame, df_r: pd.DataFrame) -> None:
    """Renders Tab 1: High-level System KPIs, Trends, Stage Comparisons, and Recent Log."""
    if df_s.empty:
        st.warning("No sessions match the current global filter criteria.")
        return

    # Careful denominator definition: Completed vs Incomplete/Aborted
    total_sessions = len(df_s)
    succ_sessions = int((df_s["final_status"] == "SUCCESS").sum())
    aborted_inc = int(df_s["final_status"].isin(["ABORTED", "INCOMPLETE"]).sum())
    completed_denom = total_sessions - aborted_inc

    overall_succ_rate = safe_div(succ_sessions, total_sessions, 0.0) * 100.0
    completed_succ_rate = safe_div(succ_sessions, completed_denom, 0.0) * 100.0
    avg_verif_dur = df_s["verification_duration_sec"].mean()
    avg_resp_delay = df_s["alarm_response_delay_sec"].mean()
    total_sensor_errs = int(df_s["total_sensor_errors"].sum())

    # 6 KPI Cards
    k1, k2, k3, k4, k5, k6 = st.columns(6)
    k1.markdown(
        render_kpi_card(
            "Total Sessions",
            f"{total_sessions}",
            f"{completed_denom} Completed | {aborted_inc} Aborted",
            THEME["electric_blue"],
        ),
        unsafe_allow_html=True,
    )
    k2.markdown(
        render_kpi_card(
            "Successful Sessions",
            f"{succ_sessions}",
            "Verified Wakefulness (Stage 1-3)",
            THEME["success"],
        ),
        unsafe_allow_html=True,
    )
    k3.markdown(
        render_kpi_card(
            "Overall Success Rate",
            f"{overall_succ_rate:.1f}%",
            f"Excl. Aborted: {completed_succ_rate:.1f}%",
            THEME["cyan"],
        ),
        unsafe_allow_html=True,
    )
    k4.markdown(
        render_kpi_card(
            "Avg Verification Duration",
            fmt_seconds(avg_verif_dur),
            "Stage 1 Start → Final Completion",
            THEME["teal"],
        ),
        unsafe_allow_html=True,
    )
    k5.markdown(
        render_kpi_card(
            "Avg Alarm Response Delay",
            fmt_seconds(avg_resp_delay),
            "Alarm Ring → Buzzer Switch Off",
            THEME["warning"],
        ),
        unsafe_allow_html=True,
    )
    k6.markdown(
        render_kpi_card(
            "Total Sensor Errors",
            f"{total_sensor_errs}",
            "LD2410C Frame / Timeout Faults",
            THEME["danger"] if total_sensor_errs > 0 else THEME["success"],
        ),
        unsafe_allow_html=True,
    )

    st.markdown('<div class="section-hdr">System Telemetry Overview Charts</div>', unsafe_allow_html=True)

    # Row 1: Chart 1 (Success Rate Trend) & Chart 2 (Outcome Donut)
    c1, c2 = st.columns([1.45, 1.0])
    with c1:
        daily = (
            df_s.groupby("session_date", as_index=False)
            .agg(
                total=("session_id", "count"),
                succ=("final_status", lambda s: (s == "SUCCESS").sum()),
            )
            .sort_values("session_date")
        )
        daily["success_rate_pct"] = (daily["succ"] / daily["total"]) * 100.0

        fig_trend = go.Figure()
        fig_trend.add_trace(
            go.Scatter(
                x=daily["session_date"],
                y=daily["success_rate_pct"],
                mode="lines+markers",
                name="Success Rate (%)",
                line=dict(color=THEME["cyan"], width=3),
                marker=dict(size=8, color=THEME["electric_blue"], line=dict(width=1, color="#fff")),
                fill="tozeroy",
                fillcolor="rgba(6, 182, 212, 0.12)",
            )
        )
        fig_trend.update_yaxes(title_text="Success Rate (%)", range=[0, 105])
        fig_trend.update_xaxes(title_text="Session Date")
        st.plotly_chart(
            apply_ecu_chart_theme(fig_trend, "1. Daily Session Success Rate Trend"),
            use_container_width=True,
        )

    with c2:
        outcome_counts = df_s["final_status"].value_counts().reset_index()
        outcome_counts.columns = ["final_status", "count"]
        fig_donut = px.pie(
            outcome_counts,
            names="final_status",
            values="count",
            hole=0.62,
            color="final_status",
            color_discrete_map=STATUS_COLOR_MAP,
        )
        fig_donut.update_traces(textinfo="percent+label", textposition="inside")
        st.plotly_chart(
            apply_ecu_chart_theme(fig_donut, "2. Session Outcome Distribution"),
            use_container_width=True,
        )

    # Row 2: Chart 3 (Stage Success Comparison) & Chart 4 (Stage Duration Comparison)
    c3, c4 = st.columns(2)
    with c3:
        s1_sr = safe_div(df_s["stage1_pass_count"].sum(), (df_s["stage1_pass_count"] + df_s["stage1_fail_count"]).sum(), 0.0) * 100
        s2_sr = safe_div(df_s["stage2_pass_count"].sum(), (df_s["stage2_pass_count"] + df_s["stage2_fail_count"]).sum(), 0.0) * 100
        s3_sr = safe_div(df_s["stage3_pass_count"].sum(), (df_s["stage3_pass_count"] + df_s["stage3_fail_count"]).sum(), 0.0) * 100

        df_st_perf = pd.DataFrame(
            {
                "Stage": ["Stage 1 (LDR + Memory)", "Stage 2 (Short Radar)", "Stage 3 (Extended Radar)"],
                "Success Rate (%)": [s1_sr, s2_sr, s3_sr],
            }
        )
        fig_st_perf = px.bar(
            df_st_perf,
            x="Stage",
            y="Success Rate (%)",
            text=df_st_perf["Success Rate (%)"].map(lambda v: f"{v:.1f}%"),
            color="Stage",
            color_discrete_sequence=[THEME["electric_blue"], THEME["cyan"], THEME["teal"]],
        )
        fig_st_perf.update_traces(textposition="outside")
        fig_st_perf.update_yaxes(range=[0, 115])
        fig_st_perf.update_layout(showlegend=False)
        st.plotly_chart(
            apply_ecu_chart_theme(fig_st_perf, "3. Stage-Wise Evaluation Success Rate Comparison"),
            use_container_width=True,
        )

    with c4:
        df_st_dur = pd.DataFrame(
            {
                "Stage": ["Stage 1 (LDR + Memory)", "Stage 2 (Short Radar)", "Stage 3 (Extended Radar)"],
                "Avg Duration (s)": [
                    df_s["stage1_duration_sec"].mean(),
                    df_s["stage2_duration_sec"].mean(),
                    df_s["stage3_duration_sec"].mean(),
                ],
            }
        )
        fig_st_dur = px.bar(
            df_st_dur,
            x="Stage",
            y="Avg Duration (s)",
            text=df_st_dur["Avg Duration (s)"].map(lambda v: f"{v:.1f}s" if pd.notna(v) else "N/A"),
            color="Stage",
            color_discrete_sequence=[THEME["purple"], THEME["electric_blue"], THEME["teal"]],
        )
        fig_st_dur.update_traces(textposition="outside")
        fig_st_dur.update_layout(showlegend=False)
        st.plotly_chart(
            apply_ecu_chart_theme(fig_st_dur, "4. Average Stage Duration Comparison (Seconds)"),
            use_container_width=True,
        )

    # Recent Session Table with Inspection Selector
    st.markdown('<div class="section-hdr">Recent Alarm Sessions Telemetry Log</div>', unsafe_allow_html=True)
    recent_cols = [
        "session_id",
        "alarm_set_time",
        "alarm_off_time",
        "final_status",
        "verification_duration_sec",
        "failure_stage",
        "failure_reason",
    ]
    df_recent = df_s.sort_values("alarm_set_time", ascending=False)[recent_cols].copy()
    df_recent["verification_duration_sec"] = df_recent["verification_duration_sec"].round(1)

    st.dataframe(
        df_recent,
        use_container_width=True,
        hide_index=True,
        column_config={
            "session_id": "Session ID",
            "alarm_set_time": st.column_config.DatetimeColumn("Alarm Set Time", format="YYYY-MM-DD HH:mm:ss"),
            "alarm_off_time": st.column_config.DatetimeColumn("Alarm Off Time", format="YYYY-MM-DD HH:mm:ss"),
            "final_status": "Final Status",
            "verification_duration_sec": st.column_config.NumberColumn("Verif. Duration (s)", format="%.1f s"),
            "failure_stage": "Failure Stage",
            "failure_reason": "Failure Reason",
        },
    )


def render_tab_session_analysis(df_s: pd.DataFrame, df_r: pd.DataFrame) -> None:
    """Renders Tab 2: Session Timing KPIs, Verification Trends, and Deep Session Gantt Inspector."""
    if df_s.empty:
        st.warning("No sessions available under current filters.")
        return

    # 4 Timing KPI Cards
    k1, k2, k3, k4 = st.columns(4)
    k1.markdown(
        render_kpi_card(
            "Avg Alarm Response Delay",
            fmt_seconds(df_s["alarm_response_delay_sec"].mean()),
            f"Max: {fmt_seconds(df_s['alarm_response_delay_sec'].max())}",
            THEME["warning"],
        ),
        unsafe_allow_html=True,
    )
    k2.markdown(
        render_kpi_card(
            "Avg Stage 1 Duration",
            fmt_seconds(df_s["stage1_duration_sec"].mean()),
            "LDR Check + LED Pattern Challenge",
            THEME["purple"],
        ),
        unsafe_allow_html=True,
    )
    k3.markdown(
        render_kpi_card(
            "Avg Stage 2 Duration",
            fmt_seconds(df_s["stage2_duration_sec"].mean()),
            "Short Radar Evaluation Windows",
            THEME["electric_blue"],
        ),
        unsafe_allow_html=True,
    )
    k4.markdown(
        render_kpi_card(
            "Avg Stage 3 Duration",
            fmt_seconds(df_s["stage3_duration_sec"].mean()),
            "Extended Radar Presence Monitoring",
            THEME["teal"],
        ),
        unsafe_allow_html=True,
    )

    st.markdown('<div class="section-hdr">Cross-Session Timing & Outcome Analytics</div>', unsafe_allow_html=True)

    c1, c2 = st.columns(2)
    with c1:
        df_sorted = df_s.sort_values("alarm_set_time")
        fig_vdur = px.line(
            df_sorted,
            x="alarm_set_time",
            y="verification_duration_sec",
            color="final_status",
            markers=True,
            hover_data=["session_display_label", "session_id", "failure_stage"],
            color_discrete_map=STATUS_COLOR_MAP,
        )
        fig_vdur.update_yaxes(title_text="Verification Duration (s)")
        fig_vdur.update_xaxes(title_text="Alarm Timestamp")
        st.plotly_chart(
            apply_ecu_chart_theme(fig_vdur, "Verification Duration Trend Across Sessions"),
            use_container_width=True,
        )

    with c2:
        df_s_melt = df_sorted.melt(
            id_vars=["session_id", "session_display_label", "final_status"],
            value_vars=["alarm_response_delay_sec", "stage1_duration_sec", "stage2_duration_sec", "stage3_duration_sec"],
            var_name="Phase",
            value_name="Duration (s)",
        )
        phase_map = {
            "alarm_response_delay_sec": "0. Buzzer Response",
            "stage1_duration_sec": "1. Stage 1 (Memory)",
            "stage2_duration_sec": "2. Stage 2 (Radar Short)",
            "stage3_duration_sec": "3. Stage 3 (Radar Ext)",
        }
        df_s_melt["Phase"] = df_s_melt["Phase"].map(phase_map)
        fig_scomp = px.bar(
            df_s_melt,
            x="session_display_label",
            y="Duration (s)",
            color="Phase",
            barmode="stack",
            color_discrete_sequence=[THEME["warning"], THEME["purple"], THEME["electric_blue"], THEME["teal"]],
        )
        fig_scomp.update_xaxes(title_text="Alarm Date | Session ID", tickangle=-45)
        st.plotly_chart(
            apply_ecu_chart_theme(fig_scomp, "Stacked Phase & Stage Duration Breakdown per Session"),
            use_container_width=True,
        )

    # Deep Individual Session Inspector
    st.markdown('<div class="section-hdr">Individual Session Deep-Dive & Gantt Timeline</div>', unsafe_allow_html=True)

    available_ids = df_s["session_id"].tolist()
    default_idx = (
        available_ids.index(st.session_state["inspected_session_id"])
        if st.session_state["inspected_session_id"] in available_ids
        else len(available_ids) - 1
    )

    sel_col1, sel_col2 = st.columns([1.2, 2.8])
    with sel_col1:
        display_lookup = df_s.set_index("session_id")["session_display_label"].to_dict()
        selected_sid = st.selectbox(
            "Select Session to Inspect (Date | Session ID):",
            options=available_ids,
            index=default_idx,
            format_func=lambda sid: display_lookup.get(sid, str(sid)),
            key="session_inspector_select",
        )
        st.session_state["inspected_session_id"] = selected_sid
        s_row = df_s[df_s["session_id"] == selected_sid].iloc[0]

        status_col = STATUS_COLOR_MAP.get(s_row["final_status"], THEME["electric_blue"])
        st.markdown(
            f"""
            <div class="telemetry-box" style="border-left: 4px solid {status_col};">
                <div class="telemetry-row"><span class="telemetry-key">Session ID:</span><span class="telemetry-val">{s_row['session_id']}</span></div>
                <div class="telemetry-row"><span class="telemetry-key">Final Outcome:</span><span class="telemetry-val" style="color:{status_col};">{s_row['final_status']}</span></div>
                <div class="telemetry-row"><span class="telemetry-key">Alarm Scheduled:</span><span class="telemetry-val">{s_row['alarm_set_time']}</span></div>
                <div class="telemetry-row"><span class="telemetry-key">Ring Start:</span><span class="telemetry-val">{s_row['alarm_ring_start_time']}</span></div>
                <div class="telemetry-row"><span class="telemetry-key">Switched Off:</span><span class="telemetry-val">{s_row['alarm_off_time']} ({fmt_seconds(s_row['alarm_response_delay_sec'])})</span></div>
                <div class="telemetry-row"><span class="telemetry-key">Pattern Hits / Misses:</span><span class="telemetry-val">{int(s_row['pattern_success_count'])} / {int(s_row['pattern_failure_count'])} ({s_row['pattern_success_pct']:.1f}%)</span></div>
                <div class="telemetry-row"><span class="telemetry-key">Stage 1 Pass/Fail:</span><span class="telemetry-val">{int(s_row['stage1_pass_count'])}P / {int(s_row['stage1_fail_count'])}F</span></div>
                <div class="telemetry-row"><span class="telemetry-key">Stage 2 Pass/Fail/Err:</span><span class="telemetry-val">{int(s_row['stage2_pass_count'])}P / {int(s_row['stage2_fail_count'])}F / {int(s_row['stage2_sensor_error_count'])}E</span></div>
                <div class="telemetry-row"><span class="telemetry-key">Stage 3 Pass/Fail/Err:</span><span class="telemetry-val">{int(s_row['stage3_pass_count'])}P / {int(s_row['stage3_fail_count'])}F / {int(s_row['stage3_sensor_error_count'])}E</span></div>
                <div class="telemetry-row"><span class="telemetry-key">Failure Stage:</span><span class="telemetry-val">{s_row['failure_stage'] or 'NONE'}</span></div>
                <div class="telemetry-row"><span class="telemetry-key">Failure Reason:</span><span class="telemetry-val">{s_row['failure_reason'] or 'N/A'}</span></div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with sel_col2:
        # Construct Gantt Timeline for the selected session
        timeline_blocks = []
        if pd.notna(s_row["alarm_set_time"]) and pd.notna(s_row["alarm_ring_start_time"]):
            end_sched = max(s_row["alarm_ring_start_time"], s_row["alarm_set_time"] + timedelta(seconds=1))
            timeline_blocks.append(
                dict(Phase="1. RTC Trigger", Start=s_row["alarm_set_time"], Finish=end_sched, State="SCHEDULED")
            )
        if pd.notna(s_row["alarm_ring_start_time"]) and pd.notna(s_row["alarm_off_time"]):
            timeline_blocks.append(
                dict(Phase="2. Buzzer Ringing", Start=s_row["alarm_ring_start_time"], Finish=s_row["alarm_off_time"], State="RINGING")
            )
        if pd.notna(s_row["stage1_start_time"]) and pd.notna(s_row["stage1_end_time"]):
            timeline_blocks.append(
                dict(Phase="3. Stage 1 (Memory & LDR)", Start=s_row["stage1_start_time"], Finish=s_row["stage1_end_time"], State="STAGE 1")
            )
        if pd.notna(s_row["stage2_start_time"]) and pd.notna(s_row["stage2_end_time"]):
            timeline_blocks.append(
                dict(Phase="4. Stage 2 (Short Radar)", Start=s_row["stage2_start_time"], Finish=s_row["stage2_end_time"], State="STAGE 2")
            )
        if pd.notna(s_row["stage3_start_time"]) and pd.notna(s_row["stage3_end_time"]):
            timeline_blocks.append(
                dict(Phase="5. Stage 3 (Ext Radar)", Start=s_row["stage3_start_time"], Finish=s_row["stage3_end_time"], State="STAGE 3")
            )

        if timeline_blocks:
            df_tl = pd.DataFrame(timeline_blocks)
            fig_tl = px.timeline(
                df_tl,
                x_start="Start",
                x_end="Finish",
                y="Phase",
                color="State",
                color_discrete_sequence=[THEME["text_secondary"], THEME["warning"], THEME["purple"], THEME["electric_blue"], THEME["teal"]],
            )
            fig_tl.update_yaxes(autorange="reversed", title_text="")
            st.plotly_chart(
                apply_ecu_chart_theme(fig_tl, f"Execution Sequence Gantt Timeline — {selected_sid}", height=330),
                use_container_width=True,
            )

    # Linked Radar Windows Table for Selected Session
    st.markdown(f"**Linked HLK-LD2410C Radar Windows for Session `{selected_sid}`**")
    df_r_sess = df_r[df_r["session_id"] == selected_sid].sort_values(["stage_number", "window_index"])
    if df_r_sess.empty:
        st.info("No radar evaluation windows recorded for this session (terminated prior to Stage 2).")
    else:
        st.dataframe(df_r_sess, use_container_width=True, hide_index=True)


def render_tab_radar_analysis(
    df_s: pd.DataFrame, df_r: pd.DataFrame, has_energy_cols: bool
) -> None:
    """Renders Tab 3: HLK-LD2410C mmWave Radar Activity, Energy Signatures, and Window Logs."""
    st.info(
        "ℹ️ **Engineering Telemetry Note:** HLK-LD2410C radar movement and stationary sample measurements reflect physical target kinematics inside the evaluation zone. They are displayed alongside—but do not independently override—the ESP32 firmware's multi-stage PASS/FAIL verification state machine."
    )

    if df_r.empty:
        st.warning("No radar evaluation windows match the active filters.")
        return

    # 5 Radar KPI Cards
    total_win = len(df_r)
    total_valid_samp = int(df_r["valid_sample_count"].sum())
    mov_samp = int(df_r["movement_sample_count"].sum())
    stat_samp = int(df_r["stationary_sample_count"].sum())
    radar_errs = int(df_r["sensor_error_count"].sum())

    k1, k2, k3, k4, k5 = st.columns(5)
    k1.markdown(
        render_kpi_card("Total Radar Windows", f"{total_win}", "Stage 2 + Stage 3 Windows", THEME["electric_blue"]),
        unsafe_allow_html=True,
    )
    k2.markdown(
        render_kpi_card("Valid Radar Samples", f"{total_valid_samp:,}", "10Hz Valid Frame Captures", THEME["cyan"]),
        unsafe_allow_html=True,
    )
    k3.markdown(
        render_kpi_card(
            "Movement Samples",
            f"{mov_samp:,}",
            f"{safe_div(mov_samp, total_valid_samp, 0)*100:.1f}% of Valid Samples",
            THEME["teal"],
        ),
        unsafe_allow_html=True,
    )
    k4.markdown(
        render_kpi_card(
            "Stationary Samples",
            f"{stat_samp:,}",
            f"{safe_div(stat_samp, total_valid_samp, 0)*100:.1f}% of Valid Samples",
            THEME["purple"],
        ),
        unsafe_allow_html=True,
    )
    k5.markdown(
        render_kpi_card(
            "Sensor Error Count",
            f"{radar_errs}",
            "UART Checksum / Frame Drops",
            THEME["danger"] if radar_errs > 0 else THEME["success"],
        ),
        unsafe_allow_html=True,
    )

    st.markdown('<div class="section-hdr">HLK-LD2410C Kinematic & Window Evaluation Analytics</div>', unsafe_allow_html=True)

    # Row 1: Chart 1 (Movement vs Stationary) & Chart 2 (Radar Activity Timeline)
    c1, c2 = st.columns(2)
    with c1:
        df_r_grp = (
            df_r.groupby("stage_label", as_index=False)
            .agg(
                Movement_Pct=("movement_pct", "mean"),
                Stationary_Pct=("stationary_pct", "mean"),
            )
            .melt(id_vars="stage_label", var_name="Activity Type", value_name="Percentage (%)")
        )
        fig_ms = px.bar(
            df_r_grp,
            x="stage_label",
            y="Percentage (%)",
            color="Activity Type",
            barmode="group",
            text=df_r_grp["Percentage (%)"].map(lambda v: f"{v:.1f}%"),
            color_discrete_sequence=[THEME["cyan"], THEME["purple"]],
        )
        fig_ms.update_yaxes(range=[0, 110])
        st.plotly_chart(
            apply_ecu_chart_theme(fig_ms, "1. Movement vs Stationary Sample Percentage by Stage"),
            use_container_width=True,
        )

    with c2:
        df_r_time = df_r.sort_values("window_start_time").reset_index(drop=True)
        df_r_time["global_win_seq"] = df_r_time.index + 1
        fig_rt = go.Figure()
        fig_rt.add_trace(
            go.Scatter(
                x=df_r_time["global_win_seq"],
                y=df_r_time["movement_pct"],
                customdata=df_r_time[["session_display_label", "stage_label", "window_index"]].to_numpy(),
                hovertemplate="Window %{x}<br>%{customdata[0]}<br>%{customdata[1]}<br>Window index: %{customdata[2]}<br>Movement: %{y:.1f}%<extra></extra>",
                mode="lines",
                name="Movement %",
                line=dict(color=THEME["cyan"], width=2),
            )
        )
        fig_rt.add_trace(
            go.Scatter(
                x=df_r_time["global_win_seq"],
                y=df_r_time["stationary_pct"],
                customdata=df_r_time[["session_display_label", "stage_label", "window_index"]].to_numpy(),
                hovertemplate="Window %{x}<br>%{customdata[0]}<br>%{customdata[1]}<br>Window index: %{customdata[2]}<br>Stationary: %{y:.1f}%<extra></extra>",
                mode="lines",
                name="Stationary %",
                line=dict(color=THEME["purple"], width=2, dash="dot"),
            )
        )
        fig_rt.update_xaxes(title_text="Sequential Evaluation Window Index")
        fig_rt.update_yaxes(title_text="Sample Share (%)")
        st.plotly_chart(
            apply_ecu_chart_theme(fig_rt, "2. Radar Activity Timeline Across Evaluation Windows"),
            use_container_width=True,
        )

    # Row 2: Chart 3 (Stage 2 vs Stage 3 Box Comparison) & Chart 4 (Window PASS/FAIL Distribution)
    c3, c4 = st.columns(2)
    with c3:
        fig_s2s3 = px.box(
            df_r,
            x="stage_label",
            y="movement_pct",
            color="window_result",
            points="outliers",
            color_discrete_map=STATUS_COLOR_MAP,
        )
        fig_s2s3.update_xaxes(title_text="Verification Stage")
        fig_s2s3.update_yaxes(title_text="Movement Sample Percentage (%)")
        st.plotly_chart(
            apply_ecu_chart_theme(fig_s2s3, "3. Stage 2 vs Stage 3 Movement Distribution by Window Outcome"),
            use_container_width=True,
        )

    with c4:
        win_dist = df_r.groupby(["stage_label", "window_result"], as_index=False).size()
        fig_wres = px.bar(
            win_dist,
            x="stage_label",
            y="size",
            color="window_result",
            barmode="group",
            color_discrete_map=STATUS_COLOR_MAP,
        )
        fig_wres.update_xaxes(title_text="Verification Stage")
        fig_wres.update_yaxes(title_text="Window Count")
        st.plotly_chart(
            apply_ecu_chart_theme(fig_wres, "4. Evaluation Window PASS / FAIL Distribution"),
            use_container_width=True,
        )

    # Row 3: Chart 5 (Sensor Error Trend) & Chart 6 (Radar Energy Statistics if present)
    c5, c6 = st.columns(2)
    with c5:
        # Add the alarm date to each session label for easier comparison.
        # Keep session_id as hover information so the complete ID remains available.
        session_dates = df_s[["session_id", "alarm_set_time"]].copy()
        session_dates["alarm_set_time"] = pd.to_datetime(
            session_dates["alarm_set_time"], errors="coerce"
        )
        session_dates = session_dates.dropna(subset=["alarm_set_time"])
        session_dates = session_dates.drop_duplicates(subset=["session_id"], keep="first")
        session_dates["session_label"] = (
            session_dates["alarm_set_time"].dt.strftime("%d-%b-%Y")
            + " | "
            + session_dates["session_id"].astype(str)
        )

        err_by_sess = (
            df_r.groupby(["session_id", "stage_label"], as_index=False)["sensor_error_count"].sum()
        )
        err_by_sess = err_by_sess.merge(
            session_dates[["session_id", "session_label"]],
            on="session_id",
            how="left",
        )
        err_by_sess["session_label"] = err_by_sess["session_label"].fillna(
            err_by_sess["session_id"].astype(str)
        )

        fig_err = px.bar(
            err_by_sess,
            x="session_label",
            y="sensor_error_count",
            color="stage_label",
            color_discrete_sequence=[THEME["warning"], THEME["danger"]],
            hover_data=["session_id"],
        )
        fig_err.update_xaxes(title_text="Alarm Date | Session ID", tickangle=-45)
        fig_err.update_yaxes(title_text="Sensor Error Count")
        st.plotly_chart(
            apply_ecu_chart_theme(fig_err, "5. Radar Sensor Error Trend Across Sessions"),
            use_container_width=True,
        )

    with c6:
        if has_energy_cols:
            df_e_melt = df_r.melt(
                id_vars=["stage_label", "window_result"],
                value_vars=OPTIONAL_RADAR_ENERGY_COLS,
                var_name="Energy Metric",
                value_name="Energy Value",
            )
            fig_eng = px.box(
                df_e_melt,
                x="Energy Metric",
                y="Energy Value",
                color="stage_label",
                color_discrete_sequence=[THEME["cyan"], THEME["teal"]],
            )
            st.plotly_chart(
                apply_ecu_chart_theme(fig_eng, "6. HLK-LD2410C Moving & Stationary Target Energy Statistics"),
                use_container_width=True,
            )
        else:
            st.info(
                "Radar target energy columns (`moving_energy_avg`, `stationary_energy_avg`, `moving_energy_max`, `stationary_energy_max`) were not present in the uploaded dataset. Energy chart omitted without fabricating values."
            )

    # Radar Window Table
    st.markdown('<div class="section-hdr">Radar Evaluation Window Telemetry Table</div>', unsafe_allow_html=True)
    r_table_cols = [
        "session_id",
        "stage_number",
        "window_index",
        "window_start_time",
        "window_end_time",
        "window_duration_sec",
        "movement_sample_count",
        "stationary_sample_count",
        "movement_pct",
        "window_result",
        "sensor_error_count",
    ]
    st.dataframe(
        df_r[r_table_cols].round(1),
        use_container_width=True,
        hide_index=True,
    )


def render_tab_stage_analysis(df_s: pd.DataFrame, df_r: pd.DataFrame) -> None:
    """Renders Tab 4: Three-Stage Architectural Comparison and Root-Cause Failure Analytics."""
    if df_s.empty:
        st.warning("No session records match the current filter selection.")
        return

    st.markdown('<div class="section-hdr">Three-Stage Verification Architecture Breakdown</div>', unsafe_allow_html=True)

    # Calculate Stage-level Aggregates
    s1_evals = (df_s["stage1_pass_count"] + df_s["stage1_fail_count"]).sum()
    s1_sr = safe_div(df_s["stage1_pass_count"].sum(), s1_evals, 0.0) * 100.0
    s1_fr = safe_div(df_s["stage1_fail_count"].sum(), s1_evals, 0.0) * 100.0

    s2_evals = (df_s["stage2_pass_count"] + df_s["stage2_fail_count"]).sum()
    s2_sr = safe_div(df_s["stage2_pass_count"].sum(), s2_evals, 0.0) * 100.0
    s2_fr = safe_div(df_s["stage2_fail_count"].sum(), s2_evals, 0.0) * 100.0
    s2_mov = df_r[df_r["stage_number"] == 2]["movement_pct"].mean() if not df_r.empty else np.nan

    s3_evals = (df_s["stage3_pass_count"] + df_s["stage3_fail_count"]).sum()
    s3_sr = safe_div(df_s["stage3_pass_count"].sum(), s3_evals, 0.0) * 100.0
    s3_fr = safe_div(df_s["stage3_fail_count"].sum(), s3_evals, 0.0) * 100.0
    s3_mov = df_r[df_r["stage_number"] == 3]["movement_pct"].mean() if not df_r.empty else np.nan

    sc1, sc2, sc3 = st.columns(3)
    with sc1:
        st.markdown(
            f"""
            <div class="stage-box" style="border-top: 3px solid {THEME['purple']};">
                <div class="stage-title">STAGE 1 — LDR & LED MEMORY CHALLENGE</div>
                <div class="stage-desc">Cognitive engagement & ambient light verification</div>
                <div class="telemetry-row"><span class="telemetry-key">Stage 1 Success Rate:</span><span class="telemetry-val" style="color:{THEME['success']};">{s1_sr:.1f}%</span></div>
                <div class="telemetry-row"><span class="telemetry-key">Stage 1 Failure Rate:</span><span class="telemetry-val" style="color:{THEME['danger']};">{s1_fr:.1f}%</span></div>
                <div class="telemetry-row"><span class="telemetry-key">Avg Stage 1 Duration:</span><span class="telemetry-val">{fmt_seconds(df_s['stage1_duration_sec'].mean())}</span></div>
                <div class="telemetry-row"><span class="telemetry-key">Pattern Success Rate:</span><span class="telemetry-val">{df_s['pattern_success_pct'].mean():.1f}%</span></div>
                <div class="telemetry-row"><span class="telemetry-key">Total Pattern Failures:</span><span class="telemetry-val">{int(df_s['pattern_failure_count'].sum())}</span></div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with sc2:
        st.markdown(
            f"""
            <div class="stage-box" style="border-top: 3px solid {THEME['electric_blue']};">
                <div class="stage-title">STAGE 2 — SHORT RADAR VERIFICATION</div>
                <div class="stage-desc">Initial non-contact physical activity check</div>
                <div class="telemetry-row"><span class="telemetry-key">Window Pass Rate:</span><span class="telemetry-val" style="color:{THEME['success']};">{s2_sr:.1f}%</span></div>
                <div class="telemetry-row"><span class="telemetry-key">Window Fail Rate:</span><span class="telemetry-val" style="color:{THEME['danger']};">{s2_fr:.1f}%</span></div>
                <div class="telemetry-row"><span class="telemetry-key">Avg Stage 2 Duration:</span><span class="telemetry-val">{fmt_seconds(df_s['stage2_duration_sec'].mean())}</span></div>
                <div class="telemetry-row"><span class="telemetry-key">Evaluation Windows:</span><span class="telemetry-val">{int(s2_evals)}</span></div>
                <div class="telemetry-row"><span class="telemetry-key">Avg Radar Movement:</span><span class="telemetry-val">{f'{s2_mov:.1f}%' if pd.notna(s2_mov) else 'N/A'}</span></div>
                <div class="telemetry-row"><span class="telemetry-key">Stage 2 Sensor Errors:</span><span class="telemetry-val">{int(df_s['stage2_sensor_error_count'].sum())}</span></div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with sc3:
        st.markdown(
            f"""
            <div class="stage-box" style="border-top: 3px solid {THEME['teal']};">
                <div class="stage-title">STAGE 3 — EXTENDED RADAR VERIFICATION</div>
                <div class="stage-desc">Sustained wakefulness & anti-relapse monitoring</div>
                <div class="telemetry-row"><span class="telemetry-key">Window Pass Rate:</span><span class="telemetry-val" style="color:{THEME['success']};">{s3_sr:.1f}%</span></div>
                <div class="telemetry-row"><span class="telemetry-key">Window Fail Rate:</span><span class="telemetry-val" style="color:{THEME['danger']};">{s3_fr:.1f}%</span></div>
                <div class="telemetry-row"><span class="telemetry-key">Avg Stage 3 Duration:</span><span class="telemetry-val">{fmt_seconds(df_s['stage3_duration_sec'].mean())}</span></div>
                <div class="telemetry-row"><span class="telemetry-key">Evaluation Windows:</span><span class="telemetry-val">{int(s3_evals)}</span></div>
                <div class="telemetry-row"><span class="telemetry-key">Avg Radar Movement:</span><span class="telemetry-val">{f'{s3_mov:.1f}%' if pd.notna(s3_mov) else 'N/A'}</span></div>
                <div class="telemetry-row"><span class="telemetry-key">Stage 3 Sensor Errors:</span><span class="telemetry-val">{int(df_s['stage3_sensor_error_count'].sum())}</span></div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown('<div class="section-hdr">Stage Performance & Failure Root-Cause Analysis</div>', unsafe_allow_html=True)

    c1, c2 = st.columns(2)
    with c1:
        df_s_ord = df_s.sort_values("alarm_set_time")
        fig_pat = go.Figure()
        fig_pat.add_trace(
            go.Scatter(
                x=df_s_ord["session_display_label"],
                y=df_s_ord["pattern_success_pct"],
                customdata=df_s_ord[["session_id"]].to_numpy(),
                hovertemplate="%{x}<br>Session ID: %{customdata[0]}<br>Pattern success: %{y:.1f}%<extra></extra>",
                mode="lines+markers",
                name="Pattern Success %",
                line=dict(color=THEME["purple"], width=2.5),
            )
        )
        fig_pat.update_yaxes(title_text="Pattern Success (%)", range=[0, 105])
        fig_pat.update_xaxes(title_text="Alarm Date | Session ID", tickangle=-45)
        st.plotly_chart(
            apply_ecu_chart_theme(fig_pat, "Stage 1 Memory Challenge Accuracy Trend"),
            use_container_width=True,
        )

    with c2:
        df_comp = pd.DataFrame(
            {
                "Stage": ["Stage 1", "Stage 2", "Stage 3"],
                "Evaluations Failed": [
                    int(df_s["stage1_fail_count"].sum()),
                    int(df_s["stage2_fail_count"].sum()),
                    int(df_s["stage3_fail_count"].sum()),
                ],
                "Sensor Errors": [
                    0,
                    int(df_s["stage2_sensor_error_count"].sum()),
                    int(df_s["stage3_sensor_error_count"].sum()),
                ],
            }
        ).melt(id_vars="Stage", var_name="Metric", value_name="Count")

        fig_ferr = px.bar(
            df_comp,
            x="Stage",
            y="Count",
            color="Metric",
            barmode="group",
            color_discrete_sequence=[THEME["danger"], THEME["warning"]],
        )
        st.plotly_chart(
            apply_ecu_chart_theme(fig_ferr, "Stage-Wise Failed Evaluations vs Sensor Hardware Errors"),
            use_container_width=True,
        )

    # Failure Analysis Section
    df_failed = df_s[df_s["final_status"] != "SUCCESS"].copy()
    if df_failed.empty:
        st.success("Zero failed, timed-out, or aborted sessions in the currently filtered dataset.")
    else:
        f_col1, f_col2 = st.columns(2)
        with f_col1:
            st_counts = (
                df_failed["failure_stage"]
                .replace("", "UNSPECIFIED")
                .value_counts()
                .reset_index()
            )
            st_counts.columns = ["failure_stage", "count"]
            fig_fstage = px.bar(
                st_counts,
                x="failure_stage",
                y="count",
                color="failure_stage",
                text="count",
                color_discrete_sequence=[THEME["danger"], THEME["warning"], THEME["purple"]],
            )
            fig_fstage.update_layout(showlegend=False)
            st.plotly_chart(
                apply_ecu_chart_theme(fig_fstage, "Failure Distribution by Verification Stage"),
                use_container_width=True,
            )

        with f_col2:
            rs_counts = (
                df_failed["failure_reason"]
                .replace("", "UNSPECIFIED_REASON")
                .value_counts()
                .reset_index()
            )
            rs_counts.columns = ["failure_reason", "count"]
            fig_freas = px.bar(
                rs_counts,
                y="failure_reason",
                x="count",
                orientation="h",
                text="count",
                color_discrete_sequence=[THEME["warning"]],
            )
            st.plotly_chart(
                apply_ecu_chart_theme(fig_freas, "Reported Firmware Failure Reasons (Exact Telemetry)"),
                use_container_width=True,
            )


def render_tab_data_quality(
    df_s: pd.DataFrame, df_r: pd.DataFrame, val_rep: Dict[str, Any]
) -> None:
    """Renders Tab 5: Technical Dataset Inspection, 18-Point Validation Audit, and CSV Exports."""
    st.markdown('<div class="section-hdr">Dataset Provenance & Validation Audit Report</div>', unsafe_allow_html=True)

    # Validation Banners
    if val_rep["fatal_errors"]:
        for err in val_rep["fatal_errors"]:
            st.markdown(f'<div class="val-banner-err">❌ <b>FATAL ERROR:</b> {err}</div>', unsafe_allow_html=True)
    else:
        st.markdown(
            f'<div class="val-banner-ok">✅ <b>VALIDATION PASSED:</b> {len(val_rep["checks_passed"])} integrity checks verified. Ready for engineering analysis.</div>',
            unsafe_allow_html=True,
        )

    for warn in val_rep["warnings"]:
        st.markdown(f'<div class="val-banner-warn">⚠️ <b>NON-FATAL WARNING:</b> {warn}</div>', unsafe_allow_html=True)

    # Quality Metrics Summary Grid
    m = val_rep["metrics"]
    q1, q2, q3, q4, q5, q6 = st.columns(6)
    q1.markdown(
        render_kpi_card("Valid Sessions", f"{m['valid_sessions_count']} / {m['total_sessions_raw']}", f"Excluded: {m['invalid_sessions_count']}", THEME["success"]),
        unsafe_allow_html=True,
    )
    q2.markdown(
        render_kpi_card("Valid Radar Windows", f"{m['valid_radar_count']} / {m['total_radar_raw']}", f"Excluded: {m['invalid_radar_count']}", THEME["electric_blue"]),
        unsafe_allow_html=True,
    )
    q3.markdown(
        render_kpi_card("Duplicate Records", f"{m['duplicate_session_ids'] + m['duplicate_radar_records']}", f"Sess: {m['duplicate_session_ids']} | Radar: {m['duplicate_radar_records']}", THEME["warning"]),
        unsafe_allow_html=True,
    )
    q4.markdown(
        render_kpi_card("Unmatched Radar Rows", f"{m['unmatched_radar_records']}", "Orphan session_id refs", THEME["warning"]),
        unsafe_allow_html=True,
    )
    q5.markdown(
        render_kpi_card("Invalid Timestamps", f"{m['invalid_timestamps_count']}", "Malformed datetime strings", THEME["danger"] if m["invalid_timestamps_count"] > 0 else THEME["teal"]),
        unsafe_allow_html=True,
    )
    q6.markdown(
        render_kpi_card("Sensor Error Rows", f"{m['sensor_error_records']}", "Records with error_count > 0", THEME["purple"]),
        unsafe_allow_html=True,
    )

    if val_rep["excluded_records"]:
        with st.expander("Inspect Excluded / Invalid Records Log", expanded=False):
            st.dataframe(pd.DataFrame(val_rep["excluded_records"]), use_container_width=True, hide_index=True)

    # Interactive Data Explorer
    st.markdown('<div class="section-hdr">Interactive Validated Dataset Explorer</div>', unsafe_allow_html=True)
    ds_choice = st.radio(
        "Select Dataset Table to Inspect:",
        ["Validated Sessions Dataset (sessions.csv + derived features)", "Validated Radar Windows Dataset (radar_windows.csv + derived features)"],
        horizontal=True,
    )

    search_term = st.text_input("Search / Filter Table by Session ID, Status, or Failure Reason:", "")
    if "Sessions" in ds_choice:
        view_df = df_s.copy()
        if search_term:
            mask = (
                view_df["session_id"].astype(str).str.contains(search_term, case=False, na=False)
                | view_df["final_status"].astype(str).str.contains(search_term, case=False, na=False)
                | view_df["failure_reason"].astype(str).str.contains(search_term, case=False, na=False)
            )
            view_df = view_df[mask]
        st.dataframe(view_df, use_container_width=True, hide_index=True)
    else:
        view_df = df_r.copy()
        if search_term:
            mask = (
                view_df["session_id"].astype(str).str.contains(search_term, case=False, na=False)
                | view_df["window_result"].astype(str).str.contains(search_term, case=False, na=False)
            )
            view_df = view_df[mask]
        st.dataframe(view_df, use_container_width=True, hide_index=True)

    # Export / Download Controls (Never overwrites original files)
    st.markdown('<div class="section-hdr">Export Validated & Processed Telemetry CSVs</div>', unsafe_allow_html=True)
    dl1, dl2, dl3 = st.columns(3)

    # 1. Validated Sessions CSV (Strict primary schema)
    clean_s_export = val_rep["clean_sessions"][SESSIONS_SCHEMA].to_csv(index=False).encode("utf-8")
    dl1.download_button(
        label="⬇️ Download Validated sessions.csv",
        data=clean_s_export,
        file_name="validated_sessions.csv",
        mime="text/csv",
        use_container_width=True,
    )

    # 2. Validated Radar Windows CSV
    avail_r_cols = [c for c in RADAR_SCHEMA if c in val_rep["clean_radar"].columns]
    clean_r_export = val_rep["clean_radar"][avail_r_cols].to_csv(index=False).encode("utf-8")
    dl2.download_button(
        label="⬇️ Download Validated radar_windows.csv",
        data=clean_r_export,
        file_name="validated_radar_windows.csv",
        mime="text/csv",
        use_container_width=True,
    )

    # 3. Full Analysis Summary CSV (with all derived features)
    summary_export = df_s.to_csv(index=False).encode("utf-8")
    dl3.download_button(
        label="⬇️ Download Full Analysis Summary CSV",
        data=summary_export,
        file_name="wakeverify_analysis_summary.csv",
        mime="text/csv",
        use_container_width=True,
    )


# ==============================================================================
# 9. MAIN APPLICATION ENTRY & SIDEBAR CONTROLLER
# ==============================================================================

def main() -> None:
    st.set_page_config(
        page_title=f"{APP_NAME} — {APP_SUBTITLE}",
        page_icon="⏰",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    st.markdown(ECU_CSS, unsafe_allow_html=True)
    init_session_state()

    # ---------------- SIDEBAR NAVIGATION & CONTROLS ----------------
    with st.sidebar:
        st.markdown(
            f"""
            <div style="margin-bottom: 14px;">
                <div style="font-size: 1.45rem; font-weight: 800; color: {THEME['cyan']}; letter-spacing: 0.5px;">
                    ⚡ {APP_NAME}
                </div>
                <div style="font-size: 0.78rem; font-weight: 600; color: {THEME['text_primary']}; margin-top: 2px;">
                    {APP_SUBTITLE}
                </div>
                <div style="font-size: 0.72rem; color: {THEME['text_secondary']}; margin-top: 2px;">
                    {APP_DESC}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        op_mode = st.radio(
            "OPERATING MODE",
            options=["Simulation Mode", "CSV Upload Mode"],
            index=0,
            help="Both modes feed into the exact same validation and analytics pipeline.",
        )

        st.markdown("---")

        # Mode-Specific Configuration Controls
        if op_mode == "Simulation Mode":
            st.markdown("**Simulation Telemetry Generator**")
            sim_n = st.slider("Number of Alarm Sessions", min_value=7, max_value=120, value=st.session_state["sim_params"]["num_sessions"], step=1)
            sim_dates = st.date_input(
                "Simulation Date Range (Min 7 Days)",
                value=(st.session_state["sim_params"]["start_date"], st.session_state["sim_params"]["end_date"]),
            )
            sim_seed = st.number_input("Random Seed (Reproducible)", min_value=1, max_value=999999, value=st.session_state["sim_params"]["seed"])
            sim_sr = st.slider("Approx. Session Success Rate (%)", min_value=20, max_value=100, value=st.session_state["sim_params"]["success_rate"])

            c_inc1, c_inc2 = st.columns(2)
            sim_err = c_inc1.checkbox("Sensor Errors", value=st.session_state["sim_params"]["inc_errors"])
            sim_inc = c_inc2.checkbox("Incomplete", value=st.session_state["sim_params"]["inc_incomplete"])
            sim_fail = st.checkbox("Include Occasional Stage Failures", value=st.session_state["sim_params"]["inc_failures"])

            start_clicked = st.button("🚀 Start Analysis", type="primary", use_container_width=True)
            reanalyze_clicked = st.button("🔄 Re-Analyze Dataset", use_container_width=True)

            if start_clicked or reanalyze_clicked:
                if isinstance(sim_dates, tuple) and len(sim_dates) == 2:
                    d_start, d_end = sim_dates
                else:
                    d_start = date.today() - timedelta(days=14)
                    d_end = date.today()

                st.session_state["sim_params"] = {
                    "num_sessions": sim_n,
                    "start_date": d_start,
                    "end_date": d_end,
                    "seed": int(sim_seed),
                    "success_rate": sim_sr,
                    "inc_errors": sim_err,
                    "inc_incomplete": sim_inc,
                    "inc_failures": sim_fail,
                }
                df_sim_s, df_sim_r = generate_simulated_datasets(
                    num_sessions=sim_n,
                    start_date=d_start,
                    end_date=d_end,
                    seed=int(sim_seed),
                    target_success_rate=float(sim_sr),
                    include_sensor_errors=sim_err,
                    include_incomplete=sim_inc,
                    include_failures=sim_fail,
                )
                run_pipeline_from_source(
                    source_label=f"Synthetic Engine (Seed={sim_seed})",
                    df_s_raw=df_sim_s,
                    df_r_raw=df_sim_r,
                    filenames=["simulated_sessions.csv", "simulated_radar_windows.csv"],
                )

        else:
            st.markdown("**ESP32 Telemetry CSV Upload**")
            up_s = st.file_uploader("1. Upload Session Data (`sessions.csv`)", type=["csv"], key="up_sess")
            up_r = st.file_uploader("2. Upload Radar Window Data (`radar_windows.csv`)", type=["csv"], key="up_rad")

            parsed_up_s, parsed_up_r = None, None
            if up_s is not None:
                try:
                    parsed_up_s = pd.read_csv(up_s)
                    st.caption(f"✅ `{up_s.name}` ({up_s.size / 1024:.1f} KB) — {len(parsed_up_s)} rows detected")
                except Exception as exc:
                    st.error(f"Failed to decode `{up_s.name}`: {exc}")

            if up_r is not None:
                try:
                    parsed_up_r = pd.read_csv(up_r)
                    st.caption(f"✅ `{up_r.name}` ({up_r.size / 1024:.1f} KB) — {len(parsed_up_r)} rows detected")
                except Exception as exc:
                    st.error(f"Failed to decode `{up_r.name}`: {exc}")

            both_uploaded = (parsed_up_s is not None) and (parsed_up_r is not None)
            if not both_uploaded:
                st.info("Upload both `sessions.csv` and `radar_windows.csv`, then press **Start Analysis**.")

            start_csv = st.button(
                "🚀 Start Analysis",
                type="primary",
                disabled=not both_uploaded,
                use_container_width=True,
            )
            reanalyze_csv = st.button(
                "🔄 Re-Analyze Uploaded Data",
                disabled=st.session_state["raw_sessions"] is None,
                use_container_width=True,
            )

            if start_csv and both_uploaded:
                run_pipeline_from_source(
                    source_label="Uploaded ESP32 CSV Files",
                    df_s_raw=parsed_up_s,
                    df_r_raw=parsed_up_r,
                    filenames=[up_s.name, up_r.name],
                )
            elif reanalyze_csv and st.session_state["raw_sessions"] is not None:
                run_pipeline_from_source(
                    source_label=st.session_state["data_source_label"],
                    df_s_raw=st.session_state["raw_sessions"],
                    df_r_raw=st.session_state["raw_radar"],
                    filenames=st.session_state["uploaded_filenames"],
                )

        # Clear / Reset Dataset Button
        if st.button("🗑️ Clear / Reset Dataset", use_container_width=True):
            st.session_state["analysis_ready"] = False
            st.session_state["processed_sessions"] = None
            st.session_state["processed_radar"] = None
            st.session_state["validation_report"] = None
            st.session_state["data_source_label"] = "Cleared"
            st.rerun()

        st.markdown("---")

        # Live System Telemetry Status Box
        n_sess_stat = len(st.session_state["processed_sessions"]) if st.session_state["processed_sessions"] is not None else 0
        n_rad_stat = len(st.session_state["processed_radar"]) if st.session_state["processed_radar"] is not None else 0
        ds_state_str = "ACTIVE" if st.session_state["analysis_ready"] else "STANDBY"
        ds_color = THEME["success"] if st.session_state["analysis_ready"] else THEME["warning"]

        st.markdown(
            f"""
            <div class="telemetry-box">
                <div style="font-weight:700; color:{THEME['cyan']}; margin-bottom:4px;">SYSTEM TELEMETRY STATUS</div>
                <div class="telemetry-row"><span class="telemetry-key">Pipeline Status:</span><span class="telemetry-val" style="color:{ds_color};">{ds_state_str}</span></div>
                <div class="telemetry-row"><span class="telemetry-key">Data Source:</span><span class="telemetry-val">{st.session_state['data_source_label']}</span></div>
                <div class="telemetry-row"><span class="telemetry-key">Valid Sessions:</span><span class="telemetry-val">{n_sess_stat}</span></div>
                <div class="telemetry-row"><span class="telemetry-key">Radar Windows:</span><span class="telemetry-val">{n_rad_stat}</span></div>
                <div class="telemetry-row"><span class="telemetry-key">Last Analysis:</span><span class="telemetry-val">{st.session_state['last_analysis_time']}</span></div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    # ---------------- MAIN HEADER BANNER ----------------
    st.markdown(
        f"""
        <div class="ecu-header">
            <div>
                <div class="ecu-title">⚡ {APP_NAME} — {APP_SUBTITLE}</div>
                <div class="ecu-subtitle">{APP_DESC}</div>
            </div>
            <div class="ecu-badge">{HARDWARE_STACK}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Check if dataset has been analyzed yet
    if not st.session_state["analysis_ready"]:
        if st.session_state["validation_report"] is not None and not st.session_state["validation_report"]["is_valid_to_proceed"]:
            st.error("Dataset validation failed with fatal errors. Inspect details below:")
            for err in st.session_state["validation_report"]["fatal_errors"]:
                st.markdown(f'<div class="val-banner-err">❌ {err}</div>', unsafe_allow_html=True)
        else:
            st.markdown(
                f"""
                <div style="background-color:{THEME['bg_card']}; border:1px dashed {THEME['border_bright']}; border-radius:8px; padding:36px; text-align:center; margin-top:24px;">
                    <h3 style="color:{THEME['cyan']}; margin-bottom:8px;">WakeVerify Telemetry Engine Ready</h3>
                    <p style="color:{THEME['text_secondary']}; max-width:680px; margin:0 auto 16px auto;">
                        Configure simulation parameters or upload exported ESP32 <code>sessions.csv</code> and <code>radar_windows.csv</code> logs in the left sidebar, then click <b>🚀 Start Analysis</b> to initialize the analytics pipeline.
                    </p>
                </div>
                """,
                unsafe_allow_html=True,
            )
        return

    df_s_proc: pd.DataFrame = st.session_state["processed_sessions"]
    df_r_proc: pd.DataFrame = st.session_state["processed_radar"]
    val_rep: Dict[str, Any] = st.session_state["validation_report"]

    # ---------------- GLOBAL CROSS-TAB FILTER BAR ----------------
    min_d = df_s_proc["session_date"].min()
    max_d = df_s_proc["session_date"].max()
    all_sids = sorted(df_s_proc["session_id"].unique().tolist())
    all_statuses = sorted(df_s_proc["final_status"].unique().tolist())
    all_win_res = sorted(df_r_proc["window_result"].unique().tolist()) if not df_r_proc.empty else ["PASS", "FAIL"]

    with st.expander("🎛️ Global Telemetry Filters (Applied Across All Dashboard Tabs)", expanded=False):
        gf1, gf2, gf3 = st.columns([1.2, 1.4, 1.4])
        f_dates = gf1.date_input("Filter Date Range", value=(min_d, max_d), key="gf_dates")
        f_sessions = gf2.multiselect("Filter Specific Session IDs (Empty = All)", options=all_sids, default=[], key="gf_sids")
        f_statuses = gf3.multiselect("Filter Final Session Status", options=all_statuses, default=all_statuses, key="gf_status")

        gf4, gf5, gf6, gf7 = st.columns([1.1, 1.3, 1.2, 0.8])
        f_stages = gf4.multiselect("Radar Stage Number", options=[2, 3], default=[2, 3], key="gf_stages")
        f_win_res = gf5.multiselect("Radar Window Evaluation Result", options=all_win_res, default=all_win_res, key="gf_winres")
        f_sensor = gf6.selectbox(
            "Sensor Error Status",
            options=["All Records", "Zero Sensor Errors Only", "With Sensor Errors Only"],
            index=0,
            key="gf_sensor",
        )
        with gf7:
            st.write("")
            if st.button("🔄 Reset Filters", use_container_width=True):
                for k in ["gf_dates", "gf_sids", "gf_status", "gf_stages", "gf_winres", "gf_sensor"]:
                    if k in st.session_state:
                        del st.session_state[k]
                st.rerun()

    # Apply global filters without rerunning simulation or feature extraction
    date_tuple = f_dates if (isinstance(f_dates, tuple) and len(f_dates) == 2) else (min_d, max_d)
    df_s_filt, df_r_filt = apply_global_filters(
        df_s_proc,
        df_r_proc,
        date_tuple,
        f_sessions,
        f_statuses,
        f_stages,
        f_win_res,
        f_sensor,
    )

    # ---------------- 5 PRIMARY NAVIGATION TABS ----------------
    nav_tab = st.radio(
        "PRIMARY ANALYTICS NAVIGATION",
        options=[
            "1. Overview",
            "2. Session Analysis",
            "3. Radar Analysis",
            "4. Stage Analysis",
            "5. Data & Quality",
        ],
        horizontal=True,
        label_visibility="collapsed",
    )
    st.markdown("---")

    if nav_tab.startswith("1."):
        render_tab_overview(df_s_filt, df_r_filt)
    elif nav_tab.startswith("2."):
        render_tab_session_analysis(df_s_filt, df_r_filt)
    elif nav_tab.startswith("3."):
        render_tab_radar_analysis(df_s_filt, df_r_filt, val_rep["has_energy_columns"])
    elif nav_tab.startswith("4."):
        render_tab_stage_analysis(df_s_filt, df_r_filt)
    elif nav_tab.startswith("5."):
        render_tab_data_quality(df_s_filt, df_r_filt, val_rep)


# ==============================================================================
# 10. CLI & STREAMLIT BOOTSTRAP ENTRY POINT
# ==============================================================================

if __name__ == "__main__":
    # Allows running via either `streamlit run app.py` OR `python app.py`
    if os.environ.get("WAKEVERIFY_BOOTSTRAPPED") != "1":
        try:
            from streamlit.runtime.scriptrunner import get_script_run_ctx
            if get_script_run_ctx() is None:
                os.environ["WAKEVERIFY_BOOTSTRAPPED"] = "1"
                from streamlit.web import cli as stcli
                sys.argv = ["streamlit", "run", os.path.abspath(__file__)]
                sys.exit(stcli.main())
        except Exception:
            pass
    main()# ==============================================================================
# WAKEVERIFY — BEHAVIOURAL WAKEFULNESS VERIFICATION SYSTEM
# Smart Alarm Analytics & Performance Monitoring Platform (Streamlit Edition)
# ==============================================================================
# Architecture:
# Data Source (Sim / CSV) -> 18-Point Validation Engine -> Feature Extraction
# -> Session State Cache -> Global Cross-Tab Filtering -> 5-Tab ECU UI
# ==============================================================================

import os
import sys
import io
import random
from datetime import datetime, timedelta, date
from typing import Tuple, Dict, List, Any, Optional

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

# ==============================================================================
# 1. CONFIGURATION & CONSTANTS
# ==============================================================================

APP_NAME = "WakeVerify"
APP_SUBTITLE = "Behavioural Wakefulness Verification System"
APP_DESC = "Smart Alarm Analytics & Embedded Performance Monitoring"
HARDWARE_STACK = "ESP32 • DS3231 RTC • LDR • LED Challenge • HLK-LD2410C 24GHz FMCW Radar"

# Exact Required Primary Schemas
SESSIONS_SCHEMA = [
    "session_id",
    "alarm_set_time",
    "alarm_ring_start_time",
    "alarm_off_time",
    "stage1_start_time",
    "stage1_end_time",
    "pattern_success_count",
    "pattern_failure_count",
    "stage1_pass_count",
    "stage1_fail_count",
    "stage2_start_time",
    "stage2_end_time",
    "stage2_pass_count",
    "stage2_fail_count",
    "stage2_sensor_error_count",
    "stage3_start_time",
    "stage3_end_time",
    "stage3_pass_count",
    "stage3_fail_count",
    "stage3_sensor_error_count",
    "final_status",
    "failure_stage",
    "failure_reason",
]

RADAR_SCHEMA = [
    "session_id",
    "stage_number",
    "window_index",
    "window_start_time",
    "window_end_time",
    "valid_sample_count",
    "movement_sample_count",
    "stationary_sample_count",
    "moving_energy_avg",
    "stationary_energy_avg",
    "moving_energy_max",
    "stationary_energy_max",
    "window_result",
    "sensor_error_count",
]

OPTIONAL_RADAR_ENERGY_COLS = [
    "moving_energy_avg",
    "stationary_energy_avg",
    "moving_energy_max",
    "stationary_energy_max",
]

SESSION_TIME_COLS = [
    "alarm_set_time",
    "alarm_ring_start_time",
    "alarm_off_time",
    "stage1_start_time",
    "stage1_end_time",
    "stage2_start_time",
    "stage2_end_time",
    "stage3_start_time",
    "stage3_end_time",
]

RADAR_TIME_COLS = ["window_start_time", "window_end_time"]

SESSION_NUMERIC_COLS = [
    "pattern_success_count",
    "pattern_failure_count",
    "stage1_pass_count",
    "stage1_fail_count",
    "stage2_pass_count",
    "stage2_fail_count",
    "stage2_sensor_error_count",
    "stage3_pass_count",
    "stage3_fail_count",
    "stage3_sensor_error_count",
]

RADAR_NUMERIC_COLS = [
    "stage_number",
    "window_index",
    "valid_sample_count",
    "movement_sample_count",
    "stationary_sample_count",
    "sensor_error_count",
]

VALID_FINAL_STATUSES = {"SUCCESS", "FAILURE", "TIMEOUT", "ABORTED", "INCOMPLETE"}
VALID_WINDOW_RESULTS = {"PASS", "FAIL", "ERROR", "INCOMPLETE"}
VALID_FAILURE_STAGES = {"", "NONE", "STAGE1", "STAGE2", "STAGE3", "ALARM_RING"}

# Automotive ECU Diagnostics Theme Palette
THEME = {
    "bg_primary": "#090D16",
    "bg_secondary": "#111827",
    "bg_card": "#161F33",
    "bg_card_alt": "#1E293B",
    "border": "#26334D",
    "border_bright": "#3B82F6",
    "text_primary": "#F8FAFC",
    "text_secondary": "#94A3B8",
    "text_muted": "#64748B",
    "electric_blue": "#3B82F6",
    "cyan": "#06B6D4",
    "teal": "#14B8A6",
    "success": "#10B981",
    "warning": "#F59E0B",
    "danger": "#EF4444",
    "purple": "#8B5CF6",
}

STATUS_COLOR_MAP = {
    "SUCCESS": "#16A34A",       # Green
    "PASS": "#16A34A",          # Green
    "FAILURE": "#EF4444",       # Red
    "FAIL": "#EF4444",          # Red
    "ERROR": "#F97316",         # Orange
    "TIMEOUT": "#F97316",       # Orange
    "ABORTED": "#9CA3AF",       # Grey
    "INCOMPLETE": "#9CA3AF",    # Grey
}

# ==============================================================================
# 2. EMBEDDED AUTOMOTIVE ECU CSS STYLING
# ==============================================================================

ECU_CSS = f"""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600;700&display=swap');

    html, body, [class*="css"] {{
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
        background-color: {THEME['bg_primary']};
        color: {THEME['text_primary']};
    }}

    .stApp {{
        background-color: {THEME['bg_primary']};
    }}

    /* Sidebar Styling */
    section[data-testid="stSidebar"] {{
        background-color: {THEME['bg_secondary']} !important;
        border-right: 1px solid {THEME['border']};
    }}

    /* Reduce top padding */
    .block-container {{
        padding-top: 1.5rem !important;
        padding-bottom: 2.5rem !important;
        max-width: 98% !important;
    }}

    /* ECU Header Banner */
    .ecu-header {{
        background: linear-gradient(90deg, {THEME['bg_card']} 0%, {THEME['bg_secondary']} 100%);
        border: 1px solid {THEME['border']};
        border-left: 4px solid {THEME['cyan']};
        border-radius: 8px;
        padding: 14px 20px;
        margin-bottom: 16px;
        display: flex;
        justify-content: space-between;
        align-items: center;
    }}
    .ecu-title {{
        font-size: 1.35rem;
        font-weight: 700;
        letter-spacing: 0.5px;
        color: {THEME['text_primary']};
        margin: 0;
        display: flex;
        align-items: center;
        gap: 10px;
    }}
    .ecu-subtitle {{
        font-size: 0.82rem;
        color: {THEME['cyan']};
        font-family: 'JetBrains Mono', monospace;
        margin-top: 2px;
    }}
    .ecu-badge {{
        background-color: {THEME['bg_card_alt']};
        border: 1px solid {THEME['border']};
        color: {THEME['text_secondary']};
        padding: 5px 12px;
        border-radius: 4px;
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.75rem;
    }}

    /* Custom KPI Card */
    .kpi-card {{
        background-color: {THEME['bg_card']};
        border: 1px solid {THEME['border']};
        border-top: 3px solid {THEME['electric_blue']};
        border-radius: 8px;
        padding: 14px 16px;
        height: 100%;
        transition: border-color 0.2s ease;
    }}
    .kpi-card:hover {{
        border-color: {THEME['cyan']};
    }}
    .kpi-label {{
        font-size: 0.72rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.8px;
        color: {THEME['text_secondary']};
        margin-bottom: 6px;
    }}
    .kpi-value {{
        font-family: 'JetBrains Mono', monospace;
        font-size: 1.55rem;
        font-weight: 700;
        color: {THEME['text_primary']};
        line-height: 1.2;
    }}
    .kpi-sub {{
        font-size: 0.74rem;
        color: {THEME['text_muted']};
        margin-top: 6px;
        font-family: 'JetBrains Mono', monospace;
    }}

    /* Section Headers */
    .section-hdr {{
        font-size: 0.95rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.9px;
        color: {THEME['cyan']};
        border-bottom: 1px solid {THEME['border']};
        padding-bottom: 6px;
        margin-top: 18px;
        margin-bottom: 12px;
        font-family: 'JetBrains Mono', monospace;
    }}

    /* Status Telemetry Box in Sidebar */
    .telemetry-box {{
        background-color: {THEME['bg_card']};
        border: 1px solid {THEME['border']};
        border-radius: 6px;
        padding: 12px;
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.76rem;
        line-height: 1.65;
    }}
    .telemetry-row {{
        display: flex;
        justify-content: space-between;
        border-bottom: 1px dashed {THEME['border']};
        padding: 2px 0;
    }}
    .telemetry-row:last-child {{
        border-bottom: none;
    }}
    .telemetry-key {{
        color: {THEME['text_secondary']};
    }}
    .telemetry-val {{
        color: {THEME['text_primary']};
        font-weight: 600;
    }}

    /* Validation Banners */
    .val-banner-ok {{
        background: rgba(16, 185, 129, 0.12);
        border: 1px solid {THEME['success']};
        border-left: 4px solid {THEME['success']};
        color: #A7F3D0;
        padding: 10px 14px;
        border-radius: 6px;
        font-size: 0.84rem;
        margin-bottom: 10px;
    }}
    .val-banner-warn {{
        background: rgba(245, 158, 11, 0.12);
        border: 1px solid {THEME['warning']};
        border-left: 4px solid {THEME['warning']};
        color: #FDE68A;
        padding: 10px 14px;
        border-radius: 6px;
        font-size: 0.84rem;
        margin-bottom: 10px;
    }}
    .val-banner-err {{
        background: rgba(239, 68, 68, 0.14);
        border: 1px solid {THEME['danger']};
        border-left: 4px solid {THEME['danger']};
        color: #FECACA;
        padding: 10px 14px;
        border-radius: 6px;
        font-size: 0.84rem;
        margin-bottom: 10px;
    }}

    /* Stage Architecture Cards */
    .stage-box {{
        background-color: {THEME['bg_card']};
        border: 1px solid {THEME['border']};
        border-radius: 8px;
        padding: 16px;
        height: 100%;
    }}
    .stage-title {{
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.9rem;
        font-weight: 700;
        color: {THEME['cyan']};
        margin-bottom: 4px;
    }}
    .stage-desc {{
        font-size: 0.78rem;
        color: {THEME['text_secondary']};
        margin-bottom: 12px;
    }}
</style>
"""


# ==============================================================================
# 3. HELPER & UI RENDERING UTILITIES
# ==============================================================================

def render_kpi_card(
    label: str,
    value: str,
    subtext: str = "",
    accent_color: str = THEME["electric_blue"],
) -> str:
    """Generates HTML for an automotive ECU-styled KPI metric card."""
    return f"""
    <div class="kpi-card" style="border-top-color: {accent_color};">
        <div class="kpi-label">{label}</div>
        <div class="kpi-value">{value}</div>
        <div class="kpi-sub">{subtext}</div>
    </div>
    """


def apply_ecu_chart_theme(
    fig: go.Figure, title: str = "", height: int = 340
) -> go.Figure:
    """Applies consistent dark graphite/navy ECU styling to any Plotly figure."""
    fig.update_layout(
        title=dict(
            text=title,
            font=dict(
                family="JetBrains Mono, monospace",
                size=13,
                color=THEME["text_primary"],
            ),
            x=0.01,
            y=0.96,
        ),
        height=height,
        paper_bgcolor=THEME["bg_card"],
        plot_bgcolor=THEME["bg_card"],
        font=dict(family="Inter, sans-serif", size=11, color=THEME["text_secondary"]),
        margin=dict(l=42, r=22, t=46, b=38),
        legend=dict(
            bgcolor="rgba(17, 24, 39, 0.7)",
            bordercolor=THEME["border"],
            borderwidth=1,
            font=dict(size=10, color=THEME["text_primary"]),
        ),
        hovermode="closest",
    )
    fig.update_xaxes(
        showgrid=True,
        gridcolor=THEME["border"],
        zeroline=False,
        linecolor=THEME["border"],
        tickfont=dict(size=10, color=THEME["text_secondary"]),
    )
    fig.update_yaxes(
        showgrid=True,
        gridcolor=THEME["border"],
        zeroline=False,
        linecolor=THEME["border"],
        tickfont=dict(size=10, color=THEME["text_secondary"]),
    )
    return fig


def safe_div(num: float, den: float, default: float = np.nan) -> float:
    """Performs safe scalar division handling zero or NaN denominators."""
    if pd.isna(num) or pd.isna(den) or den == 0:
        return default
    return float(num) / float(den)


def fmt_seconds(sec: float) -> str:
    """Formats seconds into a readable engineering string (s or m:ss)."""
    if pd.isna(sec):
        return "N/A"
    sec = float(sec)
    if sec < 90:
        return f"{sec:.1f} s"
    mins = int(sec // 60)
    rem = sec % 60
    return f"{mins}m {rem:04.1f}s ({sec:.0f}s)"


# ==============================================================================
# 4. REALISTIC EMBEDDED SIMULATION ENGINE (MODE 1)
# ==============================================================================

def generate_simulated_datasets(
    num_sessions: int,
    start_date: date,
    end_date: date,
    seed: int,
    target_success_rate: float,
    include_sensor_errors: bool,
    include_incomplete: bool,
    include_failures: bool,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    Generates logically consistent ESP32 sessions.csv and radar_windows.csv datasets.
    Strictly respects sequential stage timestamps, window bounds, and sample counts.
    """
    rng = random.Random(seed)
    np_rng = np.random.default_rng(seed)

    total_days = max(1, (end_date - start_date).days + 1)
    sessions_rows = []
    radar_rows = []

    for idx in range(num_sessions):
        session_id = f"WV_{start_date.strftime('%Y%m')}_{idx + 1:03d}"
        day_offset = int((idx * total_days) // max(1, num_sessions))
        curr_date = start_date + timedelta(days=day_offset)

        # Typical morning alarm between 05:30 and 07:30
        alarm_hour = rng.choice([5, 6, 6, 6, 7])
        alarm_min = rng.choice([0, 15, 30, 45])
        alarm_set_dt = datetime(
            curr_date.year, curr_date.month, curr_date.day, alarm_hour, alarm_min, 0
        )

        # DS3231 RTC triggers within 0-2 seconds of scheduled set time
        alarm_ring_dt = alarm_set_dt + timedelta(seconds=rng.randint(0, 2))
        resp_delay = rng.randint(4, 48)
        alarm_off_dt = alarm_ring_dt + timedelta(seconds=resp_delay)

        # Decide overall session fate
        roll = rng.random()
        eff_success_prob = target_success_rate / 100.0

        if not include_failures and not include_incomplete:
            chosen_fate = "SUCCESS"
        else:
            if roll < eff_success_prob:
                chosen_fate = "SUCCESS"
            else:
                fail_pool = []
                if include_failures:
                    fail_pool.extend(["FAIL_S1", "FAIL_S2", "FAIL_S3", "TIMEOUT_S1", "TIMEOUT_S2"])
                if include_incomplete:
                    fail_pool.extend(["ABORTED_S2", "INCOMPLETE_S3"])
                if not fail_pool:
                    chosen_fate = "SUCCESS"
                else:
                    chosen_fate = rng.choice(fail_pool)

        # ---------------- STAGE 1: LDR + LED Memory Challenge ----------------
        s1_start_dt = alarm_off_dt + timedelta(seconds=rng.randint(1, 3))
        s1_dur = rng.randint(18, 65)
        s1_end_dt = s1_start_dt + timedelta(seconds=s1_dur)

        if chosen_fate in ("FAIL_S1", "TIMEOUT_S1"):
            pat_succ = rng.randint(0, 2)
            pat_fail = rng.randint(3, 5)
            s1_pass, s1_fail = 0, 1
            final_status = "TIMEOUT" if chosen_fate == "TIMEOUT_S1" else "FAILURE"
            failure_stage = "STAGE1"
            failure_reason = (
                "S1_MEMORY_CHALLENGE_TIMEOUT"
                if chosen_fate == "TIMEOUT_S1"
                else rng.choice(["LED_PATTERN_MISMATCH_LIMIT", "AMBIENT_LIGHT_LDR_THRESHOLD_FAIL"])
            )
            sessions_rows.append(
                [
                    session_id,
                    alarm_set_dt.strftime("%Y-%m-%d %H:%M:%S"),
                    alarm_ring_dt.strftime("%Y-%m-%d %H:%M:%S"),
                    alarm_off_dt.strftime("%Y-%m-%d %H:%M:%S"),
                    s1_start_dt.strftime("%Y-%m-%d %H:%M:%S"),
                    s1_end_dt.strftime("%Y-%m-%d %H:%M:%S"),
                    pat_succ,
                    pat_fail,
                    s1_pass,
                    s1_fail,
                    "",
                    "",
                    0,
                    0,
                    0,
                    "",
                    "",
                    0,
                    0,
                    0,
                    final_status,
                    failure_stage,
                    failure_reason,
                ]
            )
            continue

        # Stage 1 Passed
        pat_succ = rng.randint(3, 5)
        pat_fail = rng.randint(0, 2)
        s1_pass, s1_fail = 1, 0

        # ---------------- STAGE 2: Short Radar Verification Windows ----------------
        s2_start_dt = s1_end_dt + timedelta(seconds=rng.randint(1, 3))
        num_s2_windows = rng.randint(3, 5)
        s2_win_dur = rng.randint(15, 25)

        s2_pass_cnt = 0
        s2_fail_cnt = 0
        s2_err_cnt = 0
        curr_win_start = s2_start_dt

        for w_idx in range(1, num_s2_windows + 1):
            curr_win_end = curr_win_start + timedelta(seconds=s2_win_dur)
            valid_samples = s2_win_dur * 10  # 10 Hz radar sampling

            win_err = 0
            if include_sensor_errors and rng.random() < 0.08:
                win_err = rng.randint(1, 4)
            s2_err_cnt += win_err

            # Determine window outcome
            if chosen_fate in ("FAIL_S2", "TIMEOUT_S2") and w_idx >= num_s2_windows - 1:
                win_res = "FAIL"
                s2_fail_cnt += 1
                mov_samples = int(valid_samples * rng.uniform(0.02, 0.18))
            elif chosen_fate == "ABORTED_S2" and w_idx == num_s2_windows:
                win_res = "INCOMPLETE"
                mov_samples = int(valid_samples * rng.uniform(0.05, 0.25))
            else:
                if rng.random() < 0.88:
                    win_res = "PASS"
                    s2_pass_cnt += 1
                    mov_samples = int(valid_samples * rng.uniform(0.35, 0.78))
                else:
                    win_res = "FAIL"
                    s2_fail_cnt += 1
                    mov_samples = int(valid_samples * rng.uniform(0.10, 0.28))

            stat_samples = max(0, valid_samples - mov_samples)
            mov_e_avg = round(float(np_rng.uniform(28.0, 82.0) if win_res == "PASS" else np_rng.uniform(8.0, 26.0)), 2)
            stat_e_avg = round(float(np_rng.uniform(15.0, 48.0)), 2)
            mov_e_max = round(min(100.0, mov_e_avg + float(np_rng.uniform(10.0, 25.0))), 2)
            stat_e_max = round(min(100.0, stat_e_avg + float(np_rng.uniform(8.0, 22.0))), 2)

            radar_rows.append(
                [
                    session_id,
                    2,
                    w_idx,
                    curr_win_start.strftime("%Y-%m-%d %H:%M:%S"),
                    curr_win_end.strftime("%Y-%m-%d %H:%M:%S"),
                    valid_samples,
                    mov_samples,
                    stat_samples,
                    mov_e_avg,
                    stat_e_avg,
                    mov_e_max,
                    stat_e_max,
                    win_res,
                    win_err,
                ]
            )
            curr_win_start = curr_win_end + timedelta(seconds=1)

        s2_end_dt = curr_win_end

        if chosen_fate in ("FAIL_S2", "TIMEOUT_S2", "ABORTED_S2"):
            if chosen_fate == "ABORTED_S2":
                final_status = "ABORTED"
                failure_reason = "USER_MANUAL_ABORT_S2"
            elif chosen_fate == "TIMEOUT_S2":
                final_status = "TIMEOUT"
                failure_reason = "S2_EVALUATION_WINDOW_TIMEOUT"
            else:
                final_status = "FAILURE"
                failure_reason = (
                    "LD2410C_UART_FRAME_ERR"
                    if (include_sensor_errors and s2_err_cnt > 2)
                    else "INSUFFICIENT_S2_ACTIVITY_QUOTA"
                )
            failure_stage = "STAGE2"
            sessions_rows.append(
                [
                    session_id,
                    alarm_set_dt.strftime("%Y-%m-%d %H:%M:%S"),
                    alarm_ring_dt.strftime("%Y-%m-%d %H:%M:%S"),
                    alarm_off_dt.strftime("%Y-%m-%d %H:%M:%S"),
                    s1_start_dt.strftime("%Y-%m-%d %H:%M:%S"),
                    s1_end_dt.strftime("%Y-%m-%d %H:%M:%S"),
                    pat_succ,
                    pat_fail,
                    s1_pass,
                    s1_fail,
                    s2_start_dt.strftime("%Y-%m-%d %H:%M:%S"),
                    s2_end_dt.strftime("%Y-%m-%d %H:%M:%S"),
                    s2_pass_cnt,
                    s2_fail_cnt,
                    s2_err_cnt,
                    "",
                    "",
                    0,
                    0,
                    0,
                    final_status,
                    failure_stage,
                    failure_reason,
                ]
            )
            continue

        # ---------------- STAGE 3: Extended Radar Verification ----------------
        s3_start_dt = s2_end_dt + timedelta(seconds=rng.randint(1, 3))
        num_s3_windows = rng.randint(5, 8)
        s3_win_dur = rng.randint(35, 55)  # Longer duration than Stage 2

        s3_pass_cnt = 0
        s3_fail_cnt = 0
        s3_err_cnt = 0
        curr_win_start = s3_start_dt

        for w_idx in range(1, num_s3_windows + 1):
            curr_win_end = curr_win_start + timedelta(seconds=s3_win_dur)
            valid_samples = s3_win_dur * 10

            win_err = 0
            if include_sensor_errors and rng.random() < 0.07:
                win_err = rng.randint(1, 3)
            s3_err_cnt += win_err

            if chosen_fate == "FAIL_S3" and w_idx >= num_s3_windows - 2:
                win_res = "FAIL"
                s3_fail_cnt += 1
                mov_samples = int(valid_samples * rng.uniform(0.03, 0.16))
            elif chosen_fate == "INCOMPLETE_S3" and w_idx == num_s3_windows:
                win_res = "INCOMPLETE"
                mov_samples = int(valid_samples * rng.uniform(0.10, 0.30))
            else:
                if rng.random() < 0.90:
                    win_res = "PASS"
                    s3_pass_cnt += 1
                    mov_samples = int(valid_samples * rng.uniform(0.28, 0.68))
                else:
                    win_res = "FAIL"
                    s3_fail_cnt += 1
                    mov_samples = int(valid_samples * rng.uniform(0.08, 0.22))

            stat_samples = max(0, valid_samples - mov_samples)
            mov_e_avg = round(float(np_rng.uniform(24.0, 74.0) if win_res == "PASS" else np_rng.uniform(6.0, 22.0)), 2)
            stat_e_avg = round(float(np_rng.uniform(18.0, 52.0)), 2)
            mov_e_max = round(min(100.0, mov_e_avg + float(np_rng.uniform(12.0, 26.0))), 2)
            stat_e_max = round(min(100.0, stat_e_avg + float(np_rng.uniform(10.0, 24.0))), 2)

            radar_rows.append(
                [
                    session_id,
                    3,
                    w_idx,
                    curr_win_start.strftime("%Y-%m-%d %H:%M:%S"),
                    curr_win_end.strftime("%Y-%m-%d %H:%M:%S"),
                    valid_samples,
                    mov_samples,
                    stat_samples,
                    mov_e_avg,
                    stat_e_avg,
                    mov_e_max,
                    stat_e_max,
                    win_res,
                    win_err,
                ]
            )
            curr_win_start = curr_win_end + timedelta(seconds=1)

        s3_end_dt = curr_win_end

        if chosen_fate == "FAIL_S3":
            final_status = "FAILURE"
            failure_stage = "STAGE3"
            failure_reason = (
                "LD2410C_EXTENDED_DROP_ERR"
                if (include_sensor_errors and s3_err_cnt > 2)
                else "STAGE3_SUSTAINED_WAKE_FAIL"
            )
        elif chosen_fate == "INCOMPLETE_S3":
            final_status = "ABORTED"
            failure_stage = "STAGE3"
            failure_reason = "POWER_OR_SESSION_INTERRUPTED_S3"
        else:
            final_status = "SUCCESS"
            failure_stage = ""
            failure_reason = ""

        sessions_rows.append(
            [
                session_id,
                alarm_set_dt.strftime("%Y-%m-%d %H:%M:%S"),
                alarm_ring_dt.strftime("%Y-%m-%d %H:%M:%S"),
                alarm_off_dt.strftime("%Y-%m-%d %H:%M:%S"),
                s1_start_dt.strftime("%Y-%m-%d %H:%M:%S"),
                s1_end_dt.strftime("%Y-%m-%d %H:%M:%S"),
                pat_succ,
                pat_fail,
                s1_pass,
                s1_fail,
                s2_start_dt.strftime("%Y-%m-%d %H:%M:%S"),
                s2_end_dt.strftime("%Y-%m-%d %H:%M:%S"),
                s2_pass_cnt,
                s2_fail_cnt,
                s2_err_cnt,
                s3_start_dt.strftime("%Y-%m-%d %H:%M:%S"),
                s3_end_dt.strftime("%Y-%m-%d %H:%M:%S"),
                s3_pass_cnt,
                s3_fail_cnt,
                s3_err_cnt,
                final_status,
                failure_stage,
                failure_reason,
            ]
        )

    df_sessions = pd.DataFrame(sessions_rows, columns=SESSIONS_SCHEMA)
    df_radar = pd.DataFrame(radar_rows, columns=RADAR_SCHEMA)
    return df_sessions, df_radar


# ==============================================================================
# 5. ROBUST 18-POINT CSV VALIDATION ENGINE
# ==============================================================================

def validate_datasets(
    df_sessions_raw: Optional[pd.DataFrame],
    df_radar_raw: Optional[pd.DataFrame],
) -> Dict[str, Any]:
    """
    Performs the 18 required integrity checks on sessions and radar datasets.
    Does not silently mutate the original uploaded dataframes.
    Returns a structured validation report plus cleaned copies for feature extraction.
    """
    report: Dict[str, Any] = {
        "fatal_errors": [],
        "warnings": [],
        "checks_passed": [],
        "metrics": {
            "total_sessions_raw": 0,
            "valid_sessions_count": 0,
            "invalid_sessions_count": 0,
            "duplicate_session_ids": 0,
            "total_radar_raw": 0,
            "valid_radar_count": 0,
            "invalid_radar_count": 0,
            "duplicate_radar_records": 0,
            "unmatched_radar_records": 0,
            "invalid_timestamps_count": 0,
            "invalid_stage_numbers": 0,
            "sensor_error_records": 0,
            "missing_optional_energy_cols": [],
        },
        "excluded_records": [],
        "has_energy_columns": True,
        "is_valid_to_proceed": False,
        "clean_sessions": pd.DataFrame(),
        "clean_radar": pd.DataFrame(),
    }

    # Check 1 & 2: Both datasets exist and are non-empty
    if df_sessions_raw is None or df_radar_raw is None:
        report["fatal_errors"].append("Both sessions.csv and radar_windows.csv must be provided.")
        return report

    if df_sessions_raw.empty:
        report["fatal_errors"].append("sessions.csv contains 0 rows.")
        return report

    df_s = df_sessions_raw.copy()
    df_r = df_radar_raw.copy()

    # Check 4: Consistent column normalization
    df_s.columns = [str(c).strip().lower() for c in df_s.columns]
    df_r.columns = [str(c).strip().lower() for c in df_r.columns]

    report["metrics"]["total_sessions_raw"] = len(df_s)
    report["metrics"]["total_radar_raw"] = len(df_r)

    # Check 3: Required columns present
    missing_s_cols = [c for c in SESSIONS_SCHEMA if c not in df_s.columns]
    required_r_base = [c for c in RADAR_SCHEMA if c not in OPTIONAL_RADAR_ENERGY_COLS]
    missing_r_cols = [c for c in required_r_base if c not in df_r.columns]

    if missing_s_cols:
        report["fatal_errors"].append(f"sessions.csv missing required columns: {', '.join(missing_s_cols)}")
    if missing_r_cols:
        report["fatal_errors"].append(f"radar_windows.csv missing required columns: {', '.join(missing_r_cols)}")

    if report["fatal_errors"]:
        return report

    report["checks_passed"].append("Required primary schemas verified for sessions.csv and radar_windows.csv.")

    # Check 17: Optional radar energy columns check
    missing_energy = [c for c in OPTIONAL_RADAR_ENERGY_COLS if c not in df_r.columns]
    if missing_energy:
        report["has_energy_columns"] = False
        report["metrics"]["missing_optional_energy_cols"] = missing_energy
        report["warnings"].append(
            f"Optional radar energy columns absent ({', '.join(missing_energy)}). Energy charts will be gracefully omitted."
        )
    else:
        # Check if all values in energy columns are NaN
        if df_r[OPTIONAL_RADAR_ENERGY_COLS].isna().all().all():
            report["has_energy_columns"] = False
            report["warnings"].append("Radar energy columns are present but contain only empty/NaN values.")

    # Check 7: Session IDs uniqueness and presence
    df_s["session_id"] = df_s["session_id"].astype(str).str.strip()
    empty_sid_mask = df_s["session_id"].isin(["", "nan", "None"])
    if empty_sid_mask.any():
        cnt = int(empty_sid_mask.sum())
        report["warnings"].append(f"Excluded {cnt} session row(s) with missing session_id.")
        for idx in df_s[empty_sid_mask].index:
            report["excluded_records"].append(
                {"dataset": "sessions.csv", "row_index": int(idx), "id": "MISSING", "reason": "Empty session_id"}
            )
        df_s = df_s[~empty_sid_mask].copy()

    dup_sid_mask = df_s.duplicated(subset=["session_id"], keep="first")
    dup_sid_cnt = int(dup_sid_mask.sum())
    report["metrics"]["duplicate_session_ids"] = dup_sid_cnt
    if dup_sid_cnt > 0:
        report["warnings"].append(f"Detected and excluded {dup_sid_cnt} duplicate session_id record(s) in sessions.csv.")
        for idx, row in df_s[dup_sid_mask].iterrows():
            report["excluded_records"].append(
                {
                    "dataset": "sessions.csv",
                    "row_index": int(idx),
                    "id": row["session_id"],
                    "reason": "Duplicate session_id",
                }
            )
        df_s = df_s[~dup_sid_mask].copy()
    else:
        report["checks_passed"].append("All session_id values in sessions.csv are unique.")

    # Check 5 (Sessions): Parse timestamps robustly
    invalid_ts_cnt = 0
    for col in SESSION_TIME_COLS:
        raw_non_empty = df_s[col].notna() & (df_s[col].astype(str).str.strip() != "")
        parsed = pd.to_datetime(df_s[col], errors="coerce")
        failed_parse = raw_non_empty & parsed.isna()
        invalid_ts_cnt += int(failed_parse.sum())
        df_s[col] = parsed

    # Essential timestamps check (alarm_set_time, alarm_ring_start_time, alarm_off_time, stage1_start_time)
    essential_ts_missing = (
        df_s["alarm_ring_start_time"].isna()
        | df_s["alarm_off_time"].isna()
        | df_s["stage1_start_time"].isna()
    )
    if essential_ts_missing.any():
        bad_cnt = int(essential_ts_missing.sum())
        report["warnings"].append(
            f"Excluded {bad_cnt} session(s) missing essential alarm/Stage 1 start timestamps."
        )
        for idx, row in df_s[essential_ts_missing].iterrows():
            report["excluded_records"].append(
                {
                    "dataset": "sessions.csv",
                    "row_index": int(idx),
                    "id": row["session_id"],
                    "reason": "Missing/invalid essential alarm or Stage 1 timestamp",
                }
            )
        df_s = df_s[~essential_ts_missing].copy()

    # Check 6 & 12 (Sessions): Numeric columns & non-negative counts
    for col in SESSION_NUMERIC_COLS:
        df_s[col] = pd.to_numeric(df_s[col], errors="coerce")
        neg_mask = df_s[col] < 0
        if neg_mask.any():
            report["warnings"].append(f"Found {int(neg_mask.sum())} negative value(s) in {col}; set to NaN.")
            df_s.loc[neg_mask, col] = np.nan

    # Check 15: Normalize final_status
    df_s["final_status"] = df_s["final_status"].astype(str).str.strip().str.upper()
    unrec_status = ~df_s["final_status"].isin(VALID_FINAL_STATUSES)
    if unrec_status.any():
        report["warnings"].append(
            f"{int(unrec_status.sum())} session(s) had unrecognized final_status values."
        )

    df_s["failure_stage"] = df_s["failure_stage"].fillna("").astype(str).str.strip().str.upper()
    df_s["failure_reason"] = df_s["failure_reason"].fillna("").astype(str).str.strip()

    # Check 11 (Sessions): Positive durations check
    neg_s1_dur = (df_s["stage1_end_time"] - df_s["stage1_start_time"]).dt.total_seconds() < 0
    neg_resp_dur = (df_s["alarm_off_time"] - df_s["alarm_ring_start_time"]).dt.total_seconds() < 0
    bad_dur_mask = neg_s1_dur.fillna(False) | neg_resp_dur.fillna(False)
    if bad_dur_mask.any():
        cnt = int(bad_dur_mask.sum())
        report["warnings"].append(f"Excluded {cnt} session(s) with negative response delay or Stage 1 duration.")
        for idx, row in df_s[bad_dur_mask].iterrows():
            report["excluded_records"].append(
                {
                    "dataset": "sessions.csv",
                    "row_index": int(idx),
                    "id": row["session_id"],
                    "reason": "Negative timestamp duration (end < start)",
                }
            )
        df_s = df_s[~bad_dur_mask].copy()

    if df_s.empty:
        report["fatal_errors"].append("Zero valid sessions remain after validation checks.")
        return report

    valid_session_ids = set(df_s["session_id"].unique())

    # ---------------- RADAR WINDOWS VALIDATION ----------------
    df_r["session_id"] = df_r["session_id"].astype(str).str.strip()

    # Check 16: Duplicate radar records (session_id, stage_number, window_index)
    dup_r_mask = df_r.duplicated(subset=["session_id", "stage_number", "window_index"], keep="first")
    dup_r_cnt = int(dup_r_mask.sum())
    report["metrics"]["duplicate_radar_records"] = dup_r_cnt
    if dup_r_cnt > 0:
        report["warnings"].append(f"Excluded {dup_r_cnt} duplicate radar window record(s).")
        for idx, row in df_r[dup_r_mask].iterrows():
            report["excluded_records"].append(
                {
                    "dataset": "radar_windows.csv",
                    "row_index": int(idx),
                    "id": f"{row['session_id']}_S{row['stage_number']}_W{row['window_index']}",
                    "reason": "Duplicate (session_id, stage_number, window_index)",
                }
            )
        df_r = df_r[~dup_r_mask].copy()

    # Check 8: Radar records reference valid session IDs
    unmatched_mask = ~df_r["session_id"].isin(valid_session_ids)
    unmatched_cnt = int(unmatched_mask.sum())
    report["metrics"]["unmatched_radar_records"] = unmatched_cnt
    if unmatched_cnt > 0:
        report["warnings"].append(
            f"Excluded {unmatched_cnt} orphan radar window(s) referencing non-existent session_id."
        )
        for idx, row in df_r[unmatched_mask].iterrows():
            report["excluded_records"].append(
                {
                    "dataset": "radar_windows.csv",
                    "row_index": int(idx),
                    "id": row["session_id"],
                    "reason": "Unmatched session_id not present in sessions.csv",
                }
            )
        df_r = df_r[~unmatched_mask].copy()
    else:
        report["checks_passed"].append("All radar evaluation windows map to valid session_id records.")

    # Check 5 (Radar): Parse radar timestamps
    for col in RADAR_TIME_COLS:
        raw_non_empty = df_r[col].notna() & (df_r[col].astype(str).str.strip() != "")
        parsed = pd.to_datetime(df_r[col], errors="coerce")
        invalid_ts_cnt += int((raw_non_empty & parsed.isna()).sum())
        df_r[col] = parsed

    report["metrics"]["invalid_timestamps_count"] = invalid_ts_cnt
    if invalid_ts_cnt > 0:
        report["warnings"].append(f"Found {invalid_ts_cnt} malformed timestamp value(s) coerced to NaT.")

    # Check 6, 9, 10, 12: Radar numeric values, stage numbers (2 or 3), window indices (>0), sample counts (>=0)
    for col in RADAR_NUMERIC_COLS:
        df_r[col] = pd.to_numeric(df_r[col], errors="coerce")

    if report["has_energy_columns"]:
        for col in OPTIONAL_RADAR_ENERGY_COLS:
            df_r[col] = pd.to_numeric(df_r[col], errors="coerce")

    invalid_stage_mask = ~df_r["stage_number"].isin([2, 3])
    invalid_stage_cnt = int(invalid_stage_mask.sum())
    report["metrics"]["invalid_stage_numbers"] = invalid_stage_cnt
    if invalid_stage_cnt > 0:
        report["warnings"].append(f"Excluded {invalid_stage_cnt} radar record(s) with invalid stage_number (expected 2 or 3).")
        for idx, row in df_r[invalid_stage_mask].iterrows():
            report["excluded_records"].append(
                {
                    "dataset": "radar_windows.csv",
                    "row_index": int(idx),
                    "id": row["session_id"],
                    "reason": f"Invalid stage_number: {row['stage_number']}",
                }
            )
        df_r = df_r[~invalid_stage_mask].copy()

    # Check 11 & 12 (Radar): Positive window duration and non-negative sample counts
    win_dur = (df_r["window_end_time"] - df_r["window_start_time"]).dt.total_seconds()
    bad_r_mask = (
        win_dur.isna()
        | (win_dur <= 0)
        | (df_r["valid_sample_count"] < 0)
        | (df_r["movement_sample_count"] < 0)
        | (df_r["stationary_sample_count"] < 0)
        | (df_r["window_index"] < 1)
    )
    if bad_r_mask.any():
        cnt = int(bad_r_mask.sum())
        report["warnings"].append(f"Excluded {cnt} radar window(s) with non-positive duration or negative sample counts.")
        for idx, row in df_r[bad_r_mask].iterrows():
            report["excluded_records"].append(
                {
                    "dataset": "radar_windows.csv",
                    "row_index": int(idx),
                    "id": f"{row['session_id']}_W{row['window_index']}",
                    "reason": "Non-positive window duration or negative sample counts",
                }
            )
        df_r = df_r[~bad_r_mask].copy()

    # Check 13: Activity sample count consistency check
    exceed_mask = (df_r["movement_sample_count"] + df_r["stationary_sample_count"]) > df_r["valid_sample_count"]
    if exceed_mask.any():
        report["warnings"].append(
            f"{int(exceed_mask.sum())} radar window(s) have (movement + stationary) > valid_sample_count (non-exclusive firmware classification noted)."
        )

    # Check 14: Normalize PASS/FAIL window_result
    df_r["window_result"] = df_r["window_result"].astype(str).str.strip().str.upper()

    # Sensor errors count metric
    s_err_rec = int(
        ((df_s["stage2_sensor_error_count"].fillna(0) + df_s["stage3_sensor_error_count"].fillna(0)) > 0).sum()
        + (df_r["sensor_error_count"].fillna(0) > 0).sum()
    )
    report["metrics"]["sensor_error_records"] = s_err_rec

    report["metrics"]["valid_sessions_count"] = len(df_s)
    report["metrics"]["invalid_sessions_count"] = report["metrics"]["total_sessions_raw"] - len(df_s)
    report["metrics"]["valid_radar_count"] = len(df_r)
    report["metrics"]["invalid_radar_count"] = report["metrics"]["total_radar_raw"] - len(df_r)

    report["clean_sessions"] = df_s.reset_index(drop=True)
    report["clean_radar"] = df_r.reset_index(drop=True)
    report["is_valid_to_proceed"] = True
    report["checks_passed"].append(
        f"Validation complete: {len(df_s)} valid sessions and {len(df_r)} valid radar windows ready for feature extraction."
    )
    return report


# ==============================================================================
# 6. DATA PROCESSING & DERIVED FEATURE EXTRACTION PIPELINE
# ==============================================================================

def extract_features(
    df_s_clean: pd.DataFrame, df_r_clean: pd.DataFrame
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    Calculates all session-level and radar-window derived features once per analysis run.
    Respects safe division rules and preserves missing values without silent zeroing.
    """
    df_s = df_s_clean.copy()
    df_r = df_r_clean.copy()

    # --- 1. Session-Level Derived Features ---
    # Alarm Response Delay = alarm_off_time - alarm_ring_start_time
    df_s["alarm_response_delay_sec"] = (
        df_s["alarm_off_time"] - df_s["alarm_ring_start_time"]
    ).dt.total_seconds()

    # Stage Durations = stageX_end_time - stageX_start_time
    df_s["stage1_duration_sec"] = (
        df_s["stage1_end_time"] - df_s["stage1_start_time"]
    ).dt.total_seconds()
    df_s["stage2_duration_sec"] = (
        df_s["stage2_end_time"] - df_s["stage2_start_time"]
    ).dt.total_seconds()
    df_s["stage3_duration_sec"] = (
        df_s["stage3_end_time"] - df_s["stage3_start_time"]
    ).dt.total_seconds()

    # Verification completion time is the latest stage end timestamp recorded
    df_s["verification_end_time"] = df_s[
        ["stage1_end_time", "stage2_end_time", "stage3_end_time"]
    ].max(axis=1)

    # Verification Duration = verification_completion_time - stage1_start_time
    df_s["verification_duration_sec"] = (
        df_s["verification_end_time"] - df_s["stage1_start_time"]
    ).dt.total_seconds()

    # Pattern Success & Failure Percentages (safe division)
    total_pat_attempts = df_s["pattern_success_count"] + df_s["pattern_failure_count"]
    df_s["pattern_success_pct"] = np.where(
        total_pat_attempts > 0,
        (df_s["pattern_success_count"] / total_pat_attempts) * 100.0,
        np.nan,
    )
    df_s["pattern_failure_pct"] = np.where(
        total_pat_attempts > 0,
        (df_s["pattern_failure_count"] / total_pat_attempts) * 100.0,
        np.nan,
    )

    # Stage-wise Evaluation Success Percentages per session
    s1_elig = df_s["stage1_pass_count"] + df_s["stage1_fail_count"]
    df_s["stage1_success_pct"] = np.where(
        s1_elig > 0, (df_s["stage1_pass_count"] / s1_elig) * 100.0, np.nan
    )

    s2_elig = df_s["stage2_pass_count"] + df_s["stage2_fail_count"]
    df_s["stage2_success_pct"] = np.where(
        s2_elig > 0, (df_s["stage2_pass_count"] / s2_elig) * 100.0, np.nan
    )

    s3_elig = df_s["stage3_pass_count"] + df_s["stage3_fail_count"]
    df_s["stage3_success_pct"] = np.where(
        s3_elig > 0, (df_s["stage3_pass_count"] / s3_elig) * 100.0, np.nan
    )

    # Total sensor errors per session
    df_s["total_sensor_errors"] = df_s["stage2_sensor_error_count"].fillna(0) + df_s[
        "stage3_sensor_error_count"
    ].fillna(0)
    df_s["has_sensor_error"] = df_s["total_sensor_errors"] > 0

    # Session Date for trend grouping and display-only graph labels.
    # This does NOT alter the uploaded CSV/input schema or session_id values.
    df_s["session_date"] = df_s["alarm_set_time"].dt.date
    df_s["session_display_label"] = (
        df_s["alarm_set_time"].dt.strftime("%d-%b-%Y").fillna("Unknown Date")
        + " | "
        + df_s["session_id"].astype(str)
    )

    # --- 2. Radar-Window Derived Features ---
    if not df_r.empty:
        df_r["window_duration_sec"] = (
            df_r["window_end_time"] - df_r["window_start_time"]
        ).dt.total_seconds()

        # Safe denominator: valid_sample_count > 0
        valid_den = df_r["valid_sample_count"]
        df_r["movement_pct"] = np.where(
            valid_den > 0,
            (df_r["movement_sample_count"] / valid_den) * 100.0,
            np.nan,
        )
        df_r["stationary_pct"] = np.where(
            valid_den > 0,
            (df_r["stationary_sample_count"] / valid_den) * 100.0,
            np.nan,
        )
        df_r["sensor_error_rate_pct"] = np.where(
            valid_den > 0,
            (df_r["sensor_error_count"] / valid_den) * 100.0,
            np.nan,
        )
        df_r["has_sensor_error"] = df_r["sensor_error_count"].fillna(0) > 0
        df_r["stage_label"] = df_r["stage_number"].map(
            {2: "Stage 2 (Short Radar)", 3: "Stage 3 (Extended Radar)"}
        )

        # Aggregate session-wise radar summaries back onto df_s
        r_agg = (
            df_r.groupby("session_id", as_index=False)
            .agg(
                radar_windows_count=("window_index", "count"),
                avg_movement_pct=("movement_pct", "mean"),
                avg_stationary_pct=("stationary_pct", "mean"),
            )
        )
        df_s = df_s.merge(r_agg, on="session_id", how="left")
        df_s["radar_windows_count"] = df_s["radar_windows_count"].fillna(0).astype(int)
        label_lookup = df_s.set_index("session_id")["session_display_label"]
        df_r["session_display_label"] = df_r["session_id"].map(label_lookup)
    else:
        df_s["radar_windows_count"] = 0
        df_s["avg_movement_pct"] = np.nan
        df_s["avg_stationary_pct"] = np.nan
        df_r["session_display_label"] = pd.Series(dtype="object")

    return df_s, df_r


# ==============================================================================
# 7. STATE MANAGEMENT & FILTERING LOGIC
# ==============================================================================

def init_session_state() -> None:
    """Initializes persistent Streamlit session state keys."""
    defaults = {
        "analysis_ready": False,
        "data_source_label": "Not Loaded",
        "uploaded_filenames": [],
        "last_analysis_time": "Never",
        "raw_sessions": None,
        "raw_radar": None,
        "processed_sessions": None,
        "processed_radar": None,
        "validation_report": None,
        "sim_params": {
            "num_sessions": 35,
            "start_date": date.today() - timedelta(days=14),
            "end_date": date.today(),
            "seed": 42,
            "success_rate": 78,
            "inc_errors": True,
            "inc_incomplete": True,
            "inc_failures": True,
        },
        "inspected_session_id": None,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


def run_pipeline_from_source(
    source_label: str,
    df_s_raw: pd.DataFrame,
    df_r_raw: pd.DataFrame,
    filenames: List[str],
) -> None:
    """Executes Validation -> Feature Extraction -> State Storage."""
    val_rep = validate_datasets(df_s_raw, df_r_raw)
    st.session_state["validation_report"] = val_rep
    st.session_state["raw_sessions"] = df_s_raw
    st.session_state["raw_radar"] = df_r_raw
    st.session_state["data_source_label"] = source_label
    st.session_state["uploaded_filenames"] = filenames

    if val_rep["is_valid_to_proceed"]:
        proc_s, proc_r = extract_features(
            val_rep["clean_sessions"], val_rep["clean_radar"]
        )
        st.session_state["processed_sessions"] = proc_s
        st.session_state["processed_radar"] = proc_r
        st.session_state["analysis_ready"] = True
        st.session_state["last_analysis_time"] = datetime.now().strftime(
            "%Y-%m-%d %H:%M:%S"
        )
        if not proc_s.empty:
            st.session_state["inspected_session_id"] = proc_s["session_id"].iloc[-1]
    else:
        st.session_state["analysis_ready"] = False
        st.session_state["processed_sessions"] = None
        st.session_state["processed_radar"] = None


def apply_global_filters(
    df_s: pd.DataFrame,
    df_r: pd.DataFrame,
    f_dates: Tuple[date, date],
    f_sessions: List[str],
    f_statuses: List[str],
    f_stages: List[int],
    f_win_results: List[str],
    f_sensor_status: str,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Filters already-processed DataFrames without recalculating features."""
    fs = df_s.copy()

    if len(f_dates) == 2:
        d_start, d_end = f_dates
        fs = fs[(fs["session_date"] >= d_start) & (fs["session_date"] <= d_end)]

    if f_sessions:
        fs = fs[fs["session_id"].isin(f_sessions)]

    if f_statuses:
        fs = fs[fs["final_status"].isin(f_statuses)]

    if f_sensor_status == "Zero Sensor Errors Only":
        fs = fs[~fs["has_sensor_error"]]
    elif f_sensor_status == "With Sensor Errors Only":
        fs = fs[fs["has_sensor_error"]]

    fr = df_r[df_r["session_id"].isin(fs["session_id"])].copy()

    if not fr.empty:
        if f_stages:
            fr = fr[fr["stage_number"].isin(f_stages)]
        if f_win_results:
            fr = fr[fr["window_result"].isin(f_win_results)]
        if f_sensor_status == "Zero Sensor Errors Only":
            fr = fr[~fr["has_sensor_error"]]
        elif f_sensor_status == "With Sensor Errors Only":
            fr = fr[fr["has_sensor_error"]]

    return fs, fr


# ==============================================================================
# 8. TAB RENDERING MODULES
# ==============================================================================

def render_tab_overview(df_s: pd.DataFrame, df_r: pd.DataFrame) -> None:
    """Renders Tab 1: High-level System KPIs, Trends, Stage Comparisons, and Recent Log."""
    if df_s.empty:
        st.warning("No sessions match the current global filter criteria.")
        return

    # Careful denominator definition: Completed vs Incomplete/Aborted
    total_sessions = len(df_s)
    succ_sessions = int((df_s["final_status"] == "SUCCESS").sum())
    aborted_inc = int(df_s["final_status"].isin(["ABORTED", "INCOMPLETE"]).sum())
    completed_denom = total_sessions - aborted_inc

    overall_succ_rate = safe_div(succ_sessions, total_sessions, 0.0) * 100.0
    completed_succ_rate = safe_div(succ_sessions, completed_denom, 0.0) * 100.0
    avg_verif_dur = df_s["verification_duration_sec"].mean()
    avg_resp_delay = df_s["alarm_response_delay_sec"].mean()
    total_sensor_errs = int(df_s["total_sensor_errors"].sum())

    # 6 KPI Cards
    k1, k2, k3, k4, k5, k6 = st.columns(6)
    k1.markdown(
        render_kpi_card(
            "Total Sessions",
            f"{total_sessions}",
            f"{completed_denom} Completed | {aborted_inc} Aborted",
            THEME["electric_blue"],
        ),
        unsafe_allow_html=True,
    )
    k2.markdown(
        render_kpi_card(
            "Successful Sessions",
            f"{succ_sessions}",
            "Verified Wakefulness (Stage 1-3)",
            THEME["success"],
        ),
        unsafe_allow_html=True,
    )
    k3.markdown(
        render_kpi_card(
            "Overall Success Rate",
            f"{overall_succ_rate:.1f}%",
            f"Excl. Aborted: {completed_succ_rate:.1f}%",
            THEME["cyan"],
        ),
        unsafe_allow_html=True,
    )
    k4.markdown(
        render_kpi_card(
            "Avg Verification Duration",
            fmt_seconds(avg_verif_dur),
            "Stage 1 Start → Final Completion",
            THEME["teal"],
        ),
        unsafe_allow_html=True,
    )
    k5.markdown(
        render_kpi_card(
            "Avg Alarm Response Delay",
            fmt_seconds(avg_resp_delay),
            "Alarm Ring → Buzzer Switch Off",
            THEME["warning"],
        ),
        unsafe_allow_html=True,
    )
    k6.markdown(
        render_kpi_card(
            "Total Sensor Errors",
            f"{total_sensor_errs}",
            "LD2410C Frame / Timeout Faults",
            THEME["danger"] if total_sensor_errs > 0 else THEME["success"],
        ),
        unsafe_allow_html=True,
    )

    st.markdown('<div class="section-hdr">System Telemetry Overview Charts</div>', unsafe_allow_html=True)

    # Row 1: Chart 1 (Success Rate Trend) & Chart 2 (Outcome Donut)
    c1, c2 = st.columns([1.45, 1.0])
    with c1:
        daily = (
            df_s.groupby("session_date", as_index=False)
            .agg(
                total=("session_id", "count"),
                succ=("final_status", lambda s: (s == "SUCCESS").sum()),
            )
            .sort_values("session_date")
        )
        daily["success_rate_pct"] = (daily["succ"] / daily["total"]) * 100.0

        fig_trend = go.Figure()
        fig_trend.add_trace(
            go.Scatter(
                x=daily["session_date"],
                y=daily["success_rate_pct"],
                mode="lines+markers",
                name="Success Rate (%)",
                line=dict(color=THEME["cyan"], width=3),
                marker=dict(size=8, color=THEME["electric_blue"], line=dict(width=1, color="#fff")),
                fill="tozeroy",
                fillcolor="rgba(6, 182, 212, 0.12)",
            )
        )
        fig_trend.update_yaxes(title_text="Success Rate (%)", range=[0, 105])
        fig_trend.update_xaxes(title_text="Session Date")
        st.plotly_chart(
            apply_ecu_chart_theme(fig_trend, "1. Daily Session Success Rate Trend"),
            use_container_width=True,
        )

    with c2:
        outcome_counts = df_s["final_status"].value_counts().reset_index()
        outcome_counts.columns = ["final_status", "count"]
        fig_donut = px.pie(
            outcome_counts,
            names="final_status",
            values="count",
            hole=0.62,
            color="final_status",
            color_discrete_map=STATUS_COLOR_MAP,
        )
        fig_donut.update_traces(textinfo="percent+label", textposition="inside")
        st.plotly_chart(
            apply_ecu_chart_theme(fig_donut, "2. Session Outcome Distribution"),
            use_container_width=True,
        )

    # Row 2: Chart 3 (Stage Success Comparison) & Chart 4 (Stage Duration Comparison)
    c3, c4 = st.columns(2)
    with c3:
        s1_sr = safe_div(df_s["stage1_pass_count"].sum(), (df_s["stage1_pass_count"] + df_s["stage1_fail_count"]).sum(), 0.0) * 100
        s2_sr = safe_div(df_s["stage2_pass_count"].sum(), (df_s["stage2_pass_count"] + df_s["stage2_fail_count"]).sum(), 0.0) * 100
        s3_sr = safe_div(df_s["stage3_pass_count"].sum(), (df_s["stage3_pass_count"] + df_s["stage3_fail_count"]).sum(), 0.0) * 100

        df_st_perf = pd.DataFrame(
            {
                "Stage": ["Stage 1 (LDR + Memory)", "Stage 2 (Short Radar)", "Stage 3 (Extended Radar)"],
                "Success Rate (%)": [s1_sr, s2_sr, s3_sr],
            }
        )
        fig_st_perf = px.bar(
            df_st_perf,
            x="Stage",
            y="Success Rate (%)",
            text=df_st_perf["Success Rate (%)"].map(lambda v: f"{v:.1f}%"),
            color="Stage",
            color_discrete_sequence=[THEME["electric_blue"], THEME["cyan"], THEME["teal"]],
        )
        fig_st_perf.update_traces(textposition="outside")
        fig_st_perf.update_yaxes(range=[0, 115])
        fig_st_perf.update_layout(showlegend=False)
        st.plotly_chart(
            apply_ecu_chart_theme(fig_st_perf, "3. Stage-Wise Evaluation Success Rate Comparison"),
            use_container_width=True,
        )

    with c4:
        df_st_dur = pd.DataFrame(
            {
                "Stage": ["Stage 1 (LDR + Memory)", "Stage 2 (Short Radar)", "Stage 3 (Extended Radar)"],
                "Avg Duration (s)": [
                    df_s["stage1_duration_sec"].mean(),
                    df_s["stage2_duration_sec"].mean(),
                    df_s["stage3_duration_sec"].mean(),
                ],
            }
        )
        fig_st_dur = px.bar(
            df_st_dur,
            x="Stage",
            y="Avg Duration (s)",
            text=df_st_dur["Avg Duration (s)"].map(lambda v: f"{v:.1f}s" if pd.notna(v) else "N/A"),
            color="Stage",
            color_discrete_sequence=[THEME["purple"], THEME["electric_blue"], THEME["teal"]],
        )
        fig_st_dur.update_traces(textposition="outside")
        fig_st_dur.update_layout(showlegend=False)
        st.plotly_chart(
            apply_ecu_chart_theme(fig_st_dur, "4. Average Stage Duration Comparison (Seconds)"),
            use_container_width=True,
        )

    # Recent Session Table with Inspection Selector
    st.markdown('<div class="section-hdr">Recent Alarm Sessions Telemetry Log</div>', unsafe_allow_html=True)
    recent_cols = [
        "session_id",
        "alarm_set_time",
        "alarm_off_time",
        "final_status",
        "verification_duration_sec",
        "failure_stage",
        "failure_reason",
    ]
    df_recent = df_s.sort_values("alarm_set_time", ascending=False)[recent_cols].copy()
    df_recent["verification_duration_sec"] = df_recent["verification_duration_sec"].round(1)

    st.dataframe(
        df_recent,
        use_container_width=True,
        hide_index=True,
        column_config={
            "session_id": "Session ID",
            "alarm_set_time": st.column_config.DatetimeColumn("Alarm Set Time", format="YYYY-MM-DD HH:mm:ss"),
            "alarm_off_time": st.column_config.DatetimeColumn("Alarm Off Time", format="YYYY-MM-DD HH:mm:ss"),
            "final_status": "Final Status",
            "verification_duration_sec": st.column_config.NumberColumn("Verif. Duration (s)", format="%.1f s"),
            "failure_stage": "Failure Stage",
            "failure_reason": "Failure Reason",
        },
    )


def render_tab_session_analysis(df_s: pd.DataFrame, df_r: pd.DataFrame) -> None:
    """Renders Tab 2: Session Timing KPIs, Verification Trends, and Deep Session Gantt Inspector."""
    if df_s.empty:
        st.warning("No sessions available under current filters.")
        return

    # 4 Timing KPI Cards
    k1, k2, k3, k4 = st.columns(4)
    k1.markdown(
        render_kpi_card(
            "Avg Alarm Response Delay",
            fmt_seconds(df_s["alarm_response_delay_sec"].mean()),
            f"Max: {fmt_seconds(df_s['alarm_response_delay_sec'].max())}",
            THEME["warning"],
        ),
        unsafe_allow_html=True,
    )
    k2.markdown(
        render_kpi_card(
            "Avg Stage 1 Duration",
            fmt_seconds(df_s["stage1_duration_sec"].mean()),
            "LDR Check + LED Pattern Challenge",
            THEME["purple"],
        ),
        unsafe_allow_html=True,
    )
    k3.markdown(
        render_kpi_card(
            "Avg Stage 2 Duration",
            fmt_seconds(df_s["stage2_duration_sec"].mean()),
            "Short Radar Evaluation Windows",
            THEME["electric_blue"],
        ),
        unsafe_allow_html=True,
    )
    k4.markdown(
        render_kpi_card(
            "Avg Stage 3 Duration",
            fmt_seconds(df_s["stage3_duration_sec"].mean()),
            "Extended Radar Presence Monitoring",
            THEME["teal"],
        ),
        unsafe_allow_html=True,
    )

    st.markdown('<div class="section-hdr">Cross-Session Timing & Outcome Analytics</div>', unsafe_allow_html=True)

    c1, c2 = st.columns(2)
    with c1:
        df_sorted = df_s.sort_values("alarm_set_time")
        fig_vdur = px.line(
            df_sorted,
            x="alarm_set_time",
            y="verification_duration_sec",
            color="final_status",
            markers=True,
            hover_data=["session_display_label", "session_id", "failure_stage"],
            color_discrete_map=STATUS_COLOR_MAP,
        )
        fig_vdur.update_yaxes(title_text="Verification Duration (s)")
        fig_vdur.update_xaxes(title_text="Alarm Timestamp")
        st.plotly_chart(
            apply_ecu_chart_theme(fig_vdur, "Verification Duration Trend Across Sessions"),
            use_container_width=True,
        )

    with c2:
        df_s_melt = df_sorted.melt(
            id_vars=["session_id", "session_display_label", "final_status"],
            value_vars=["alarm_response_delay_sec", "stage1_duration_sec", "stage2_duration_sec", "stage3_duration_sec"],
            var_name="Phase",
            value_name="Duration (s)",
        )
        phase_map = {
            "alarm_response_delay_sec": "0. Buzzer Response",
            "stage1_duration_sec": "1. Stage 1 (Memory)",
            "stage2_duration_sec": "2. Stage 2 (Radar Short)",
            "stage3_duration_sec": "3. Stage 3 (Radar Ext)",
        }
        df_s_melt["Phase"] = df_s_melt["Phase"].map(phase_map)
        fig_scomp = px.bar(
            df_s_melt,
            x="session_display_label",
            y="Duration (s)",
            color="Phase",
            barmode="stack",
            color_discrete_sequence=[THEME["warning"], THEME["purple"], THEME["electric_blue"], THEME["teal"]],
        )
        fig_scomp.update_xaxes(title_text="Alarm Date | Session ID", tickangle=-45)
        st.plotly_chart(
            apply_ecu_chart_theme(fig_scomp, "Stacked Phase & Stage Duration Breakdown per Session"),
            use_container_width=True,
        )

    # Deep Individual Session Inspector
    st.markdown('<div class="section-hdr">Individual Session Deep-Dive & Gantt Timeline</div>', unsafe_allow_html=True)

    available_ids = df_s["session_id"].tolist()
    default_idx = (
        available_ids.index(st.session_state["inspected_session_id"])
        if st.session_state["inspected_session_id"] in available_ids
        else len(available_ids) - 1
    )

    sel_col1, sel_col2 = st.columns([1.2, 2.8])
    with sel_col1:
        display_lookup = df_s.set_index("session_id")["session_display_label"].to_dict()
        selected_sid = st.selectbox(
            "Select Session to Inspect (Date | Session ID):",
            options=available_ids,
            index=default_idx,
            format_func=lambda sid: display_lookup.get(sid, str(sid)),
            key="session_inspector_select",
        )
        st.session_state["inspected_session_id"] = selected_sid
        s_row = df_s[df_s["session_id"] == selected_sid].iloc[0]

        status_col = STATUS_COLOR_MAP.get(s_row["final_status"], THEME["electric_blue"])
        st.markdown(
            f"""
            <div class="telemetry-box" style="border-left: 4px solid {status_col};">
                <div class="telemetry-row"><span class="telemetry-key">Session ID:</span><span class="telemetry-val">{s_row['session_id']}</span></div>
                <div class="telemetry-row"><span class="telemetry-key">Final Outcome:</span><span class="telemetry-val" style="color:{status_col};">{s_row['final_status']}</span></div>
                <div class="telemetry-row"><span class="telemetry-key">Alarm Scheduled:</span><span class="telemetry-val">{s_row['alarm_set_time']}</span></div>
                <div class="telemetry-row"><span class="telemetry-key">Ring Start:</span><span class="telemetry-val">{s_row['alarm_ring_start_time']}</span></div>
                <div class="telemetry-row"><span class="telemetry-key">Switched Off:</span><span class="telemetry-val">{s_row['alarm_off_time']} ({fmt_seconds(s_row['alarm_response_delay_sec'])})</span></div>
                <div class="telemetry-row"><span class="telemetry-key">Pattern Hits / Misses:</span><span class="telemetry-val">{int(s_row['pattern_success_count'])} / {int(s_row['pattern_failure_count'])} ({s_row['pattern_success_pct']:.1f}%)</span></div>
                <div class="telemetry-row"><span class="telemetry-key">Stage 1 Pass/Fail:</span><span class="telemetry-val">{int(s_row['stage1_pass_count'])}P / {int(s_row['stage1_fail_count'])}F</span></div>
                <div class="telemetry-row"><span class="telemetry-key">Stage 2 Pass/Fail/Err:</span><span class="telemetry-val">{int(s_row['stage2_pass_count'])}P / {int(s_row['stage2_fail_count'])}F / {int(s_row['stage2_sensor_error_count'])}E</span></div>
                <div class="telemetry-row"><span class="telemetry-key">Stage 3 Pass/Fail/Err:</span><span class="telemetry-val">{int(s_row['stage3_pass_count'])}P / {int(s_row['stage3_fail_count'])}F / {int(s_row['stage3_sensor_error_count'])}E</span></div>
                <div class="telemetry-row"><span class="telemetry-key">Failure Stage:</span><span class="telemetry-val">{s_row['failure_stage'] or 'NONE'}</span></div>
                <div class="telemetry-row"><span class="telemetry-key">Failure Reason:</span><span class="telemetry-val">{s_row['failure_reason'] or 'N/A'}</span></div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with sel_col2:
        # Construct Gantt Timeline for the selected session
        timeline_blocks = []
        if pd.notna(s_row["alarm_set_time"]) and pd.notna(s_row["alarm_ring_start_time"]):
            end_sched = max(s_row["alarm_ring_start_time"], s_row["alarm_set_time"] + timedelta(seconds=1))
            timeline_blocks.append(
                dict(Phase="1. RTC Trigger", Start=s_row["alarm_set_time"], Finish=end_sched, State="SCHEDULED")
            )
        if pd.notna(s_row["alarm_ring_start_time"]) and pd.notna(s_row["alarm_off_time"]):
            timeline_blocks.append(
                dict(Phase="2. Buzzer Ringing", Start=s_row["alarm_ring_start_time"], Finish=s_row["alarm_off_time"], State="RINGING")
            )
        if pd.notna(s_row["stage1_start_time"]) and pd.notna(s_row["stage1_end_time"]):
            timeline_blocks.append(
                dict(Phase="3. Stage 1 (Memory & LDR)", Start=s_row["stage1_start_time"], Finish=s_row["stage1_end_time"], State="STAGE 1")
            )
        if pd.notna(s_row["stage2_start_time"]) and pd.notna(s_row["stage2_end_time"]):
            timeline_blocks.append(
                dict(Phase="4. Stage 2 (Short Radar)", Start=s_row["stage2_start_time"], Finish=s_row["stage2_end_time"], State="STAGE 2")
            )
        if pd.notna(s_row["stage3_start_time"]) and pd.notna(s_row["stage3_end_time"]):
            timeline_blocks.append(
                dict(Phase="5. Stage 3 (Ext Radar)", Start=s_row["stage3_start_time"], Finish=s_row["stage3_end_time"], State="STAGE 3")
            )

        if timeline_blocks:
            df_tl = pd.DataFrame(timeline_blocks)
            fig_tl = px.timeline(
                df_tl,
                x_start="Start",
                x_end="Finish",
                y="Phase",
                color="State",
                color_discrete_sequence=[THEME["text_secondary"], THEME["warning"], THEME["purple"], THEME["electric_blue"], THEME["teal"]],
            )
            fig_tl.update_yaxes(autorange="reversed", title_text="")
            st.plotly_chart(
                apply_ecu_chart_theme(fig_tl, f"Execution Sequence Gantt Timeline — {selected_sid}", height=330),
                use_container_width=True,
            )

    # Linked Radar Windows Table for Selected Session
    st.markdown(f"**Linked HLK-LD2410C Radar Windows for Session `{selected_sid}`**")
    df_r_sess = df_r[df_r["session_id"] == selected_sid].sort_values(["stage_number", "window_index"])
    if df_r_sess.empty:
        st.info("No radar evaluation windows recorded for this session (terminated prior to Stage 2).")
    else:
        st.dataframe(df_r_sess, use_container_width=True, hide_index=True)


def render_tab_radar_analysis(
    df_s: pd.DataFrame, df_r: pd.DataFrame, has_energy_cols: bool
) -> None:
    """Renders Tab 3: HLK-LD2410C mmWave Radar Activity, Energy Signatures, and Window Logs."""
    st.info(
        "ℹ️ **Engineering Telemetry Note:** HLK-LD2410C radar movement and stationary sample measurements reflect physical target kinematics inside the evaluation zone. They are displayed alongside—but do not independently override—the ESP32 firmware's multi-stage PASS/FAIL verification state machine."
    )

    if df_r.empty:
        st.warning("No radar evaluation windows match the active filters.")
        return

    # 5 Radar KPI Cards
    total_win = len(df_r)
    total_valid_samp = int(df_r["valid_sample_count"].sum())
    mov_samp = int(df_r["movement_sample_count"].sum())
    stat_samp = int(df_r["stationary_sample_count"].sum())
    radar_errs = int(df_r["sensor_error_count"].sum())

    k1, k2, k3, k4, k5 = st.columns(5)
    k1.markdown(
        render_kpi_card("Total Radar Windows", f"{total_win}", "Stage 2 + Stage 3 Windows", THEME["electric_blue"]),
        unsafe_allow_html=True,
    )
    k2.markdown(
        render_kpi_card("Valid Radar Samples", f"{total_valid_samp:,}", "10Hz Valid Frame Captures", THEME["cyan"]),
        unsafe_allow_html=True,
    )
    k3.markdown(
        render_kpi_card(
            "Movement Samples",
            f"{mov_samp:,}",
            f"{safe_div(mov_samp, total_valid_samp, 0)*100:.1f}% of Valid Samples",
            THEME["teal"],
        ),
        unsafe_allow_html=True,
    )
    k4.markdown(
        render_kpi_card(
            "Stationary Samples",
            f"{stat_samp:,}",
            f"{safe_div(stat_samp, total_valid_samp, 0)*100:.1f}% of Valid Samples",
            THEME["purple"],
        ),
        unsafe_allow_html=True,
    )
    k5.markdown(
        render_kpi_card(
            "Sensor Error Count",
            f"{radar_errs}",
            "UART Checksum / Frame Drops",
            THEME["danger"] if radar_errs > 0 else THEME["success"],
        ),
        unsafe_allow_html=True,
    )

    st.markdown('<div class="section-hdr">HLK-LD2410C Kinematic & Window Evaluation Analytics</div>', unsafe_allow_html=True)

    # Row 1: Chart 1 (Movement vs Stationary) & Chart 2 (Radar Activity Timeline)
    c1, c2 = st.columns(2)
    with c1:
        df_r_grp = (
            df_r.groupby("stage_label", as_index=False)
            .agg(
                Movement_Pct=("movement_pct", "mean"),
                Stationary_Pct=("stationary_pct", "mean"),
            )
            .melt(id_vars="stage_label", var_name="Activity Type", value_name="Percentage (%)")
        )
        fig_ms = px.bar(
            df_r_grp,
            x="stage_label",
            y="Percentage (%)",
            color="Activity Type",
            barmode="group",
            text=df_r_grp["Percentage (%)"].map(lambda v: f"{v:.1f}%"),
            color_discrete_sequence=[THEME["cyan"], THEME["purple"]],
        )
        fig_ms.update_yaxes(range=[0, 110])
        st.plotly_chart(
            apply_ecu_chart_theme(fig_ms, "1. Movement vs Stationary Sample Percentage by Stage"),
            use_container_width=True,
        )

    with c2:
        df_r_time = df_r.sort_values("window_start_time").reset_index(drop=True)
        df_r_time["global_win_seq"] = df_r_time.index + 1
        fig_rt = go.Figure()
        fig_rt.add_trace(
            go.Scatter(
                x=df_r_time["global_win_seq"],
                y=df_r_time["movement_pct"],
                customdata=df_r_time[["session_display_label", "stage_label", "window_index"]].to_numpy(),
                hovertemplate="Window %{x}<br>%{customdata[0]}<br>%{customdata[1]}<br>Window index: %{customdata[2]}<br>Movement: %{y:.1f}%<extra></extra>",
                mode="lines",
                name="Movement %",
                line=dict(color=THEME["cyan"], width=2),
            )
        )
        fig_rt.add_trace(
            go.Scatter(
                x=df_r_time["global_win_seq"],
                y=df_r_time["stationary_pct"],
                customdata=df_r_time[["session_display_label", "stage_label", "window_index"]].to_numpy(),
                hovertemplate="Window %{x}<br>%{customdata[0]}<br>%{customdata[1]}<br>Window index: %{customdata[2]}<br>Stationary: %{y:.1f}%<extra></extra>",
                mode="lines",
                name="Stationary %",
                line=dict(color=THEME["purple"], width=2, dash="dot"),
            )
        )
        fig_rt.update_xaxes(title_text="Sequential Evaluation Window Index")
        fig_rt.update_yaxes(title_text="Sample Share (%)")
        st.plotly_chart(
            apply_ecu_chart_theme(fig_rt, "2. Radar Activity Timeline Across Evaluation Windows"),
            use_container_width=True,
        )

    # Row 2: Chart 3 (Stage 2 vs Stage 3 Box Comparison) & Chart 4 (Window PASS/FAIL Distribution)
    c3, c4 = st.columns(2)
    with c3:
        fig_s2s3 = px.box(
            df_r,
            x="stage_label",
            y="movement_pct",
            color="window_result",
            points="outliers",
            color_discrete_map=STATUS_COLOR_MAP,
        )
        fig_s2s3.update_xaxes(title_text="Verification Stage")
        fig_s2s3.update_yaxes(title_text="Movement Sample Percentage (%)")
        st.plotly_chart(
            apply_ecu_chart_theme(fig_s2s3, "3. Stage 2 vs Stage 3 Movement Distribution by Window Outcome"),
            use_container_width=True,
        )

    with c4:
        win_dist = df_r.groupby(["stage_label", "window_result"], as_index=False).size()
        fig_wres = px.bar(
            win_dist,
            x="stage_label",
            y="size",
            color="window_result",
            barmode="group",
            color_discrete_map=STATUS_COLOR_MAP,
        )
        fig_wres.update_xaxes(title_text="Verification Stage")
        fig_wres.update_yaxes(title_text="Window Count")
        st.plotly_chart(
            apply_ecu_chart_theme(fig_wres, "4. Evaluation Window PASS / FAIL Distribution"),
            use_container_width=True,
        )

    # Row 3: Chart 5 (Sensor Error Trend) & Chart 6 (Radar Energy Statistics if present)
    c5, c6 = st.columns(2)
    with c5:
        # Add the alarm date to each session label for easier comparison.
        # Keep session_id as hover information so the complete ID remains available.
        session_dates = df_s[["session_id", "alarm_set_time"]].copy()
        session_dates["alarm_set_time"] = pd.to_datetime(
            session_dates["alarm_set_time"], errors="coerce"
        )
        session_dates = session_dates.dropna(subset=["alarm_set_time"])
        session_dates = session_dates.drop_duplicates(subset=["session_id"], keep="first")
        session_dates["session_label"] = (
            session_dates["alarm_set_time"].dt.strftime("%d-%b-%Y")
            + " | "
            + session_dates["session_id"].astype(str)
        )

        err_by_sess = (
            df_r.groupby(["session_id", "stage_label"], as_index=False)["sensor_error_count"].sum()
        )
        err_by_sess = err_by_sess.merge(
            session_dates[["session_id", "session_label"]],
            on="session_id",
            how="left",
        )
        err_by_sess["session_label"] = err_by_sess["session_label"].fillna(
            err_by_sess["session_id"].astype(str)
        )

        fig_err = px.bar(
            err_by_sess,
            x="session_label",
            y="sensor_error_count",
            color="stage_label",
            color_discrete_sequence=[THEME["warning"], THEME["danger"]],
            hover_data=["session_id"],
        )
        fig_err.update_xaxes(title_text="Alarm Date | Session ID", tickangle=-45)
        fig_err.update_yaxes(title_text="Sensor Error Count")
        st.plotly_chart(
            apply_ecu_chart_theme(fig_err, "5. Radar Sensor Error Trend Across Sessions"),
            use_container_width=True,
        )

    with c6:
        if has_energy_cols:
            df_e_melt = df_r.melt(
                id_vars=["stage_label", "window_result"],
                value_vars=OPTIONAL_RADAR_ENERGY_COLS,
                var_name="Energy Metric",
                value_name="Energy Value",
            )
            fig_eng = px.box(
                df_e_melt,
                x="Energy Metric",
                y="Energy Value",
                color="stage_label",
                color_discrete_sequence=[THEME["cyan"], THEME["teal"]],
            )
            st.plotly_chart(
                apply_ecu_chart_theme(fig_eng, "6. HLK-LD2410C Moving & Stationary Target Energy Statistics"),
                use_container_width=True,
            )
        else:
            st.info(
                "Radar target energy columns (`moving_energy_avg`, `stationary_energy_avg`, `moving_energy_max`, `stationary_energy_max`) were not present in the uploaded dataset. Energy chart omitted without fabricating values."
            )

    # Radar Window Table
    st.markdown('<div class="section-hdr">Radar Evaluation Window Telemetry Table</div>', unsafe_allow_html=True)
    r_table_cols = [
        "session_id",
        "stage_number",
        "window_index",
        "window_start_time",
        "window_end_time",
        "window_duration_sec",
        "movement_sample_count",
        "stationary_sample_count",
        "movement_pct",
        "window_result",
        "sensor_error_count",
    ]
    st.dataframe(
        df_r[r_table_cols].round(1),
        use_container_width=True,
        hide_index=True,
    )


def render_tab_stage_analysis(df_s: pd.DataFrame, df_r: pd.DataFrame) -> None:
    """Renders Tab 4: Three-Stage Architectural Comparison and Root-Cause Failure Analytics."""
    if df_s.empty:
        st.warning("No session records match the current filter selection.")
        return

    st.markdown('<div class="section-hdr">Three-Stage Verification Architecture Breakdown</div>', unsafe_allow_html=True)

    # Calculate Stage-level Aggregates
    s1_evals = (df_s["stage1_pass_count"] + df_s["stage1_fail_count"]).sum()
    s1_sr = safe_div(df_s["stage1_pass_count"].sum(), s1_evals, 0.0) * 100.0
    s1_fr = safe_div(df_s["stage1_fail_count"].sum(), s1_evals, 0.0) * 100.0

    s2_evals = (df_s["stage2_pass_count"] + df_s["stage2_fail_count"]).sum()
    s2_sr = safe_div(df_s["stage2_pass_count"].sum(), s2_evals, 0.0) * 100.0
    s2_fr = safe_div(df_s["stage2_fail_count"].sum(), s2_evals, 0.0) * 100.0
    s2_mov = df_r[df_r["stage_number"] == 2]["movement_pct"].mean() if not df_r.empty else np.nan

    s3_evals = (df_s["stage3_pass_count"] + df_s["stage3_fail_count"]).sum()
    s3_sr = safe_div(df_s["stage3_pass_count"].sum(), s3_evals, 0.0) * 100.0
    s3_fr = safe_div(df_s["stage3_fail_count"].sum(), s3_evals, 0.0) * 100.0
    s3_mov = df_r[df_r["stage_number"] == 3]["movement_pct"].mean() if not df_r.empty else np.nan

    sc1, sc2, sc3 = st.columns(3)
    with sc1:
        st.markdown(
            f"""
            <div class="stage-box" style="border-top: 3px solid {THEME['purple']};">
                <div class="stage-title">STAGE 1 — LDR & LED MEMORY CHALLENGE</div>
                <div class="stage-desc">Cognitive engagement & ambient light verification</div>
                <div class="telemetry-row"><span class="telemetry-key">Stage 1 Success Rate:</span><span class="telemetry-val" style="color:{THEME['success']};">{s1_sr:.1f}%</span></div>
                <div class="telemetry-row"><span class="telemetry-key">Stage 1 Failure Rate:</span><span class="telemetry-val" style="color:{THEME['danger']};">{s1_fr:.1f}%</span></div>
                <div class="telemetry-row"><span class="telemetry-key">Avg Stage 1 Duration:</span><span class="telemetry-val">{fmt_seconds(df_s['stage1_duration_sec'].mean())}</span></div>
                <div class="telemetry-row"><span class="telemetry-key">Pattern Success Rate:</span><span class="telemetry-val">{df_s['pattern_success_pct'].mean():.1f}%</span></div>
                <div class="telemetry-row"><span class="telemetry-key">Total Pattern Failures:</span><span class="telemetry-val">{int(df_s['pattern_failure_count'].sum())}</span></div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with sc2:
        st.markdown(
            f"""
            <div class="stage-box" style="border-top: 3px solid {THEME['electric_blue']};">
                <div class="stage-title">STAGE 2 — SHORT RADAR VERIFICATION</div>
                <div class="stage-desc">Initial non-contact physical activity check</div>
                <div class="telemetry-row"><span class="telemetry-key">Window Pass Rate:</span><span class="telemetry-val" style="color:{THEME['success']};">{s2_sr:.1f}%</span></div>
                <div class="telemetry-row"><span class="telemetry-key">Window Fail Rate:</span><span class="telemetry-val" style="color:{THEME['danger']};">{s2_fr:.1f}%</span></div>
                <div class="telemetry-row"><span class="telemetry-key">Avg Stage 2 Duration:</span><span class="telemetry-val">{fmt_seconds(df_s['stage2_duration_sec'].mean())}</span></div>
                <div class="telemetry-row"><span class="telemetry-key">Evaluation Windows:</span><span class="telemetry-val">{int(s2_evals)}</span></div>
                <div class="telemetry-row"><span class="telemetry-key">Avg Radar Movement:</span><span class="telemetry-val">{f'{s2_mov:.1f}%' if pd.notna(s2_mov) else 'N/A'}</span></div>
                <div class="telemetry-row"><span class="telemetry-key">Stage 2 Sensor Errors:</span><span class="telemetry-val">{int(df_s['stage2_sensor_error_count'].sum())}</span></div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with sc3:
        st.markdown(
            f"""
            <div class="stage-box" style="border-top: 3px solid {THEME['teal']};">
                <div class="stage-title">STAGE 3 — EXTENDED RADAR VERIFICATION</div>
                <div class="stage-desc">Sustained wakefulness & anti-relapse monitoring</div>
                <div class="telemetry-row"><span class="telemetry-key">Window Pass Rate:</span><span class="telemetry-val" style="color:{THEME['success']};">{s3_sr:.1f}%</span></div>
                <div class="telemetry-row"><span class="telemetry-key">Window Fail Rate:</span><span class="telemetry-val" style="color:{THEME['danger']};">{s3_fr:.1f}%</span></div>
                <div class="telemetry-row"><span class="telemetry-key">Avg Stage 3 Duration:</span><span class="telemetry-val">{fmt_seconds(df_s['stage3_duration_sec'].mean())}</span></div>
                <div class="telemetry-row"><span class="telemetry-key">Evaluation Windows:</span><span class="telemetry-val">{int(s3_evals)}</span></div>
                <div class="telemetry-row"><span class="telemetry-key">Avg Radar Movement:</span><span class="telemetry-val">{f'{s3_mov:.1f}%' if pd.notna(s3_mov) else 'N/A'}</span></div>
                <div class="telemetry-row"><span class="telemetry-key">Stage 3 Sensor Errors:</span><span class="telemetry-val">{int(df_s['stage3_sensor_error_count'].sum())}</span></div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown('<div class="section-hdr">Stage Performance & Failure Root-Cause Analysis</div>', unsafe_allow_html=True)

    c1, c2 = st.columns(2)
    with c1:
        df_s_ord = df_s.sort_values("alarm_set_time")
        fig_pat = go.Figure()
        fig_pat.add_trace(
            go.Scatter(
                x=df_s_ord["session_display_label"],
                y=df_s_ord["pattern_success_pct"],
                customdata=df_s_ord[["session_id"]].to_numpy(),
                hovertemplate="%{x}<br>Session ID: %{customdata[0]}<br>Pattern success: %{y:.1f}%<extra></extra>",
                mode="lines+markers",
                name="Pattern Success %",
                line=dict(color=THEME["purple"], width=2.5),
            )
        )
        fig_pat.update_yaxes(title_text="Pattern Success (%)", range=[0, 105])
        fig_pat.update_xaxes(title_text="Alarm Date | Session ID", tickangle=-45)
        st.plotly_chart(
            apply_ecu_chart_theme(fig_pat, "Stage 1 Memory Challenge Accuracy Trend"),
            use_container_width=True,
        )

    with c2:
        df_comp = pd.DataFrame(
            {
                "Stage": ["Stage 1", "Stage 2", "Stage 3"],
                "Evaluations Failed": [
                    int(df_s["stage1_fail_count"].sum()),
                    int(df_s["stage2_fail_count"].sum()),
                    int(df_s["stage3_fail_count"].sum()),
                ],
                "Sensor Errors": [
                    0,
                    int(df_s["stage2_sensor_error_count"].sum()),
                    int(df_s["stage3_sensor_error_count"].sum()),
                ],
            }
        ).melt(id_vars="Stage", var_name="Metric", value_name="Count")

        fig_ferr = px.bar(
            df_comp,
            x="Stage",
            y="Count",
            color="Metric",
            barmode="group",
            color_discrete_sequence=[THEME["danger"], THEME["warning"]],
        )
        st.plotly_chart(
            apply_ecu_chart_theme(fig_ferr, "Stage-Wise Failed Evaluations vs Sensor Hardware Errors"),
            use_container_width=True,
        )

    # Failure Analysis Section
    df_failed = df_s[df_s["final_status"] != "SUCCESS"].copy()
    if df_failed.empty:
        st.success("Zero failed, timed-out, or aborted sessions in the currently filtered dataset.")
    else:
        f_col1, f_col2 = st.columns(2)
        with f_col1:
            st_counts = (
                df_failed["failure_stage"]
                .replace("", "UNSPECIFIED")
                .value_counts()
                .reset_index()
            )
            st_counts.columns = ["failure_stage", "count"]
            fig_fstage = px.bar(
                st_counts,
                x="failure_stage",
                y="count",
                color="failure_stage",
                text="count",
                color_discrete_sequence=[THEME["danger"], THEME["warning"], THEME["purple"]],
            )
            fig_fstage.update_layout(showlegend=False)
            st.plotly_chart(
                apply_ecu_chart_theme(fig_fstage, "Failure Distribution by Verification Stage"),
                use_container_width=True,
            )

        with f_col2:
            rs_counts = (
                df_failed["failure_reason"]
                .replace("", "UNSPECIFIED_REASON")
                .value_counts()
                .reset_index()
            )
            rs_counts.columns = ["failure_reason", "count"]
            fig_freas = px.bar(
                rs_counts,
                y="failure_reason",
                x="count",
                orientation="h",
                text="count",
                color_discrete_sequence=[THEME["warning"]],
            )
            st.plotly_chart(
                apply_ecu_chart_theme(fig_freas, "Reported Firmware Failure Reasons (Exact Telemetry)"),
                use_container_width=True,
            )


def render_tab_data_quality(
    df_s: pd.DataFrame, df_r: pd.DataFrame, val_rep: Dict[str, Any]
) -> None:
    """Renders Tab 5: Technical Dataset Inspection, 18-Point Validation Audit, and CSV Exports."""
    st.markdown('<div class="section-hdr">Dataset Provenance & Validation Audit Report</div>', unsafe_allow_html=True)

    # Validation Banners
    if val_rep["fatal_errors"]:
        for err in val_rep["fatal_errors"]:
            st.markdown(f'<div class="val-banner-err">❌ <b>FATAL ERROR:</b> {err}</div>', unsafe_allow_html=True)
    else:
        st.markdown(
            f'<div class="val-banner-ok">✅ <b>VALIDATION PASSED:</b> {len(val_rep["checks_passed"])} integrity checks verified. Ready for engineering analysis.</div>',
            unsafe_allow_html=True,
        )

    for warn in val_rep["warnings"]:
        st.markdown(f'<div class="val-banner-warn">⚠️ <b>NON-FATAL WARNING:</b> {warn}</div>', unsafe_allow_html=True)

    # Quality Metrics Summary Grid
    m = val_rep["metrics"]
    q1, q2, q3, q4, q5, q6 = st.columns(6)
    q1.markdown(
        render_kpi_card("Valid Sessions", f"{m['valid_sessions_count']} / {m['total_sessions_raw']}", f"Excluded: {m['invalid_sessions_count']}", THEME["success"]),
        unsafe_allow_html=True,
    )
    q2.markdown(
        render_kpi_card("Valid Radar Windows", f"{m['valid_radar_count']} / {m['total_radar_raw']}", f"Excluded: {m['invalid_radar_count']}", THEME["electric_blue"]),
        unsafe_allow_html=True,
    )
    q3.markdown(
        render_kpi_card("Duplicate Records", f"{m['duplicate_session_ids'] + m['duplicate_radar_records']}", f"Sess: {m['duplicate_session_ids']} | Radar: {m['duplicate_radar_records']}", THEME["warning"]),
        unsafe_allow_html=True,
    )
    q4.markdown(
        render_kpi_card("Unmatched Radar Rows", f"{m['unmatched_radar_records']}", "Orphan session_id refs", THEME["warning"]),
        unsafe_allow_html=True,
    )
    q5.markdown(
        render_kpi_card("Invalid Timestamps", f"{m['invalid_timestamps_count']}", "Malformed datetime strings", THEME["danger"] if m["invalid_timestamps_count"] > 0 else THEME["teal"]),
        unsafe_allow_html=True,
    )
    q6.markdown(
        render_kpi_card("Sensor Error Rows", f"{m['sensor_error_records']}", "Records with error_count > 0", THEME["purple"]),
        unsafe_allow_html=True,
    )

    if val_rep["excluded_records"]:
        with st.expander("Inspect Excluded / Invalid Records Log", expanded=False):
            st.dataframe(pd.DataFrame(val_rep["excluded_records"]), use_container_width=True, hide_index=True)

    # Interactive Data Explorer
    st.markdown('<div class="section-hdr">Interactive Validated Dataset Explorer</div>', unsafe_allow_html=True)
    ds_choice = st.radio(
        "Select Dataset Table to Inspect:",
        ["Validated Sessions Dataset (sessions.csv + derived features)", "Validated Radar Windows Dataset (radar_windows.csv + derived features)"],
        horizontal=True,
    )

    search_term = st.text_input("Search / Filter Table by Session ID, Status, or Failure Reason:", "")
    if "Sessions" in ds_choice:
        view_df = df_s.copy()
        if search_term:
            mask = (
                view_df["session_id"].astype(str).str.contains(search_term, case=False, na=False)
                | view_df["final_status"].astype(str).str.contains(search_term, case=False, na=False)
                | view_df["failure_reason"].astype(str).str.contains(search_term, case=False, na=False)
            )
            view_df = view_df[mask]
        st.dataframe(view_df, use_container_width=True, hide_index=True)
    else:
        view_df = df_r.copy()
        if search_term:
            mask = (
                view_df["session_id"].astype(str).str.contains(search_term, case=False, na=False)
                | view_df["window_result"].astype(str).str.contains(search_term, case=False, na=False)
            )
            view_df = view_df[mask]
        st.dataframe(view_df, use_container_width=True, hide_index=True)

    # Export / Download Controls (Never overwrites original files)
    st.markdown('<div class="section-hdr">Export Validated & Processed Telemetry CSVs</div>', unsafe_allow_html=True)
    dl1, dl2, dl3 = st.columns(3)

    # 1. Validated Sessions CSV (Strict primary schema)
    clean_s_export = val_rep["clean_sessions"][SESSIONS_SCHEMA].to_csv(index=False).encode("utf-8")
    dl1.download_button(
        label="⬇️ Download Validated sessions.csv",
        data=clean_s_export,
        file_name="validated_sessions.csv",
        mime="text/csv",
        use_container_width=True,
    )

    # 2. Validated Radar Windows CSV
    avail_r_cols = [c for c in RADAR_SCHEMA if c in val_rep["clean_radar"].columns]
    clean_r_export = val_rep["clean_radar"][avail_r_cols].to_csv(index=False).encode("utf-8")
    dl2.download_button(
        label="⬇️ Download Validated radar_windows.csv",
        data=clean_r_export,
        file_name="validated_radar_windows.csv",
        mime="text/csv",
        use_container_width=True,
    )

    # 3. Full Analysis Summary CSV (with all derived features)
    summary_export = df_s.to_csv(index=False).encode("utf-8")
    dl3.download_button(
        label="⬇️ Download Full Analysis Summary CSV",
        data=summary_export,
        file_name="wakeverify_analysis_summary.csv",
        mime="text/csv",
        use_container_width=True,
    )


# ==============================================================================
# 9. MAIN APPLICATION ENTRY & SIDEBAR CONTROLLER
# ==============================================================================

def main() -> None:
    st.set_page_config(
        page_title=f"{APP_NAME} — {APP_SUBTITLE}",
        page_icon="⏰",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    st.markdown(ECU_CSS, unsafe_allow_html=True)
    init_session_state()

    # ---------------- SIDEBAR NAVIGATION & CONTROLS ----------------
    with st.sidebar:
        st.markdown(
            f"""
            <div style="margin-bottom: 14px;">
                <div style="font-size: 1.45rem; font-weight: 800; color: {THEME['cyan']}; letter-spacing: 0.5px;">
                    ⚡ {APP_NAME}
                </div>
                <div style="font-size: 0.78rem; font-weight: 600; color: {THEME['text_primary']}; margin-top: 2px;">
                    {APP_SUBTITLE}
                </div>
                <div style="font-size: 0.72rem; color: {THEME['text_secondary']}; margin-top: 2px;">
                    {APP_DESC}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        op_mode = st.radio(
            "OPERATING MODE",
            options=["Simulation Mode", "CSV Upload Mode"],
            index=0,
            help="Both modes feed into the exact same validation and analytics pipeline.",
        )

        st.markdown("---")

        # Mode-Specific Configuration Controls
        if op_mode == "Simulation Mode":
            st.markdown("**Simulation Telemetry Generator**")
            sim_n = st.slider("Number of Alarm Sessions", min_value=7, max_value=120, value=st.session_state["sim_params"]["num_sessions"], step=1)
            sim_dates = st.date_input(
                "Simulation Date Range (Min 7 Days)",
                value=(st.session_state["sim_params"]["start_date"], st.session_state["sim_params"]["end_date"]),
            )
            sim_seed = st.number_input("Random Seed (Reproducible)", min_value=1, max_value=999999, value=st.session_state["sim_params"]["seed"])
            sim_sr = st.slider("Approx. Session Success Rate (%)", min_value=20, max_value=100, value=st.session_state["sim_params"]["success_rate"])

            c_inc1, c_inc2 = st.columns(2)
            sim_err = c_inc1.checkbox("Sensor Errors", value=st.session_state["sim_params"]["inc_errors"])
            sim_inc = c_inc2.checkbox("Incomplete", value=st.session_state["sim_params"]["inc_incomplete"])
            sim_fail = st.checkbox("Include Occasional Stage Failures", value=st.session_state["sim_params"]["inc_failures"])

            start_clicked = st.button("🚀 Start Analysis", type="primary", use_container_width=True)
            reanalyze_clicked = st.button("🔄 Re-Analyze Dataset", use_container_width=True)

            if start_clicked or reanalyze_clicked:
                if isinstance(sim_dates, tuple) and len(sim_dates) == 2:
                    d_start, d_end = sim_dates
                else:
                    d_start = date.today() - timedelta(days=14)
                    d_end = date.today()

                st.session_state["sim_params"] = {
                    "num_sessions": sim_n,
                    "start_date": d_start,
                    "end_date": d_end,
                    "seed": int(sim_seed),
                    "success_rate": sim_sr,
                    "inc_errors": sim_err,
                    "inc_incomplete": sim_inc,
                    "inc_failures": sim_fail,
                }
                df_sim_s, df_sim_r = generate_simulated_datasets(
                    num_sessions=sim_n,
                    start_date=d_start,
                    end_date=d_end,
                    seed=int(sim_seed),
                    target_success_rate=float(sim_sr),
                    include_sensor_errors=sim_err,
                    include_incomplete=sim_inc,
                    include_failures=sim_fail,
                )
                run_pipeline_from_source(
                    source_label=f"Synthetic Engine (Seed={sim_seed})",
                    df_s_raw=df_sim_s,
                    df_r_raw=df_sim_r,
                    filenames=["simulated_sessions.csv", "simulated_radar_windows.csv"],
                )

        else:
            st.markdown("**ESP32 Telemetry CSV Upload**")
            up_s = st.file_uploader("1. Upload Session Data (`sessions.csv`)", type=["csv"], key="up_sess")
            up_r = st.file_uploader("2. Upload Radar Window Data (`radar_windows.csv`)", type=["csv"], key="up_rad")

            parsed_up_s, parsed_up_r = None, None
            if up_s is not None:
                try:
                    parsed_up_s = pd.read_csv(up_s)
                    st.caption(f"✅ `{up_s.name}` ({up_s.size / 1024:.1f} KB) — {len(parsed_up_s)} rows detected")
                except Exception as exc:
                    st.error(f"Failed to decode `{up_s.name}`: {exc}")

            if up_r is not None:
                try:
                    parsed_up_r = pd.read_csv(up_r)
                    st.caption(f"✅ `{up_r.name}` ({up_r.size / 1024:.1f} KB) — {len(parsed_up_r)} rows detected")
                except Exception as exc:
                    st.error(f"Failed to decode `{up_r.name}`: {exc}")

            both_uploaded = (parsed_up_s is not None) and (parsed_up_r is not None)
            if not both_uploaded:
                st.info("Upload both `sessions.csv` and `radar_windows.csv`, then press **Start Analysis**.")

            start_csv = st.button(
                "🚀 Start Analysis",
                type="primary",
                disabled=not both_uploaded,
                use_container_width=True,
            )
            reanalyze_csv = st.button(
                "🔄 Re-Analyze Uploaded Data",
                disabled=st.session_state["raw_sessions"] is None,
                use_container_width=True,
            )

            if start_csv and both_uploaded:
                run_pipeline_from_source(
                    source_label="Uploaded ESP32 CSV Files",
                    df_s_raw=parsed_up_s,
                    df_r_raw=parsed_up_r,
                    filenames=[up_s.name, up_r.name],
                )
            elif reanalyze_csv and st.session_state["raw_sessions"] is not None:
                run_pipeline_from_source(
                    source_label=st.session_state["data_source_label"],
                    df_s_raw=st.session_state["raw_sessions"],
                    df_r_raw=st.session_state["raw_radar"],
                    filenames=st.session_state["uploaded_filenames"],
                )

        # Clear / Reset Dataset Button
        if st.button("🗑️ Clear / Reset Dataset", use_container_width=True):
            st.session_state["analysis_ready"] = False
            st.session_state["processed_sessions"] = None
            st.session_state["processed_radar"] = None
            st.session_state["validation_report"] = None
            st.session_state["data_source_label"] = "Cleared"
            st.rerun()

        st.markdown("---")

        # Live System Telemetry Status Box
        n_sess_stat = len(st.session_state["processed_sessions"]) if st.session_state["processed_sessions"] is not None else 0
        n_rad_stat = len(st.session_state["processed_radar"]) if st.session_state["processed_radar"] is not None else 0
        ds_state_str = "ACTIVE" if st.session_state["analysis_ready"] else "STANDBY"
        ds_color = THEME["success"] if st.session_state["analysis_ready"] else THEME["warning"]

        st.markdown(
            f"""
            <div class="telemetry-box">
                <div style="font-weight:700; color:{THEME['cyan']}; margin-bottom:4px;">SYSTEM TELEMETRY STATUS</div>
                <div class="telemetry-row"><span class="telemetry-key">Pipeline Status:</span><span class="telemetry-val" style="color:{ds_color};">{ds_state_str}</span></div>
                <div class="telemetry-row"><span class="telemetry-key">Data Source:</span><span class="telemetry-val">{st.session_state['data_source_label']}</span></div>
                <div class="telemetry-row"><span class="telemetry-key">Valid Sessions:</span><span class="telemetry-val">{n_sess_stat}</span></div>
                <div class="telemetry-row"><span class="telemetry-key">Radar Windows:</span><span class="telemetry-val">{n_rad_stat}</span></div>
                <div class="telemetry-row"><span class="telemetry-key">Last Analysis:</span><span class="telemetry-val">{st.session_state['last_analysis_time']}</span></div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    # ---------------- MAIN HEADER BANNER ----------------
    st.markdown(
        f"""
        <div class="ecu-header">
            <div>
                <div class="ecu-title">⚡ {APP_NAME} — {APP_SUBTITLE}</div>
                <div class="ecu-subtitle">{APP_DESC}</div>
            </div>
            <div class="ecu-badge">{HARDWARE_STACK}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Check if dataset has been analyzed yet
    if not st.session_state["analysis_ready"]:
        if st.session_state["validation_report"] is not None and not st.session_state["validation_report"]["is_valid_to_proceed"]:
            st.error("Dataset validation failed with fatal errors. Inspect details below:")
            for err in st.session_state["validation_report"]["fatal_errors"]:
                st.markdown(f'<div class="val-banner-err">❌ {err}</div>', unsafe_allow_html=True)
        else:
            st.markdown(
                f"""
                <div style="background-color:{THEME['bg_card']}; border:1px dashed {THEME['border_bright']}; border-radius:8px; padding:36px; text-align:center; margin-top:24px;">
                    <h3 style="color:{THEME['cyan']}; margin-bottom:8px;">WakeVerify Telemetry Engine Ready</h3>
                    <p style="color:{THEME['text_secondary']}; max-width:680px; margin:0 auto 16px auto;">
                        Configure simulation parameters or upload exported ESP32 <code>sessions.csv</code> and <code>radar_windows.csv</code> logs in the left sidebar, then click <b>🚀 Start Analysis</b> to initialize the analytics pipeline.
                    </p>
                </div>
                """,
                unsafe_allow_html=True,
            )
        return

    df_s_proc: pd.DataFrame = st.session_state["processed_sessions"]
    df_r_proc: pd.DataFrame = st.session_state["processed_radar"]
    val_rep: Dict[str, Any] = st.session_state["validation_report"]

    # ---------------- GLOBAL CROSS-TAB FILTER BAR ----------------
    min_d = df_s_proc["session_date"].min()
    max_d = df_s_proc["session_date"].max()
    all_sids = sorted(df_s_proc["session_id"].unique().tolist())
    all_statuses = sorted(df_s_proc["final_status"].unique().tolist())
    all_win_res = sorted(df_r_proc["window_result"].unique().tolist()) if not df_r_proc.empty else ["PASS", "FAIL"]

    with st.expander("🎛️ Global Telemetry Filters (Applied Across All Dashboard Tabs)", expanded=False):
        gf1, gf2, gf3 = st.columns([1.2, 1.4, 1.4])
        f_dates = gf1.date_input("Filter Date Range", value=(min_d, max_d), key="gf_dates")
        f_sessions = gf2.multiselect("Filter Specific Session IDs (Empty = All)", options=all_sids, default=[], key="gf_sids")
        f_statuses = gf3.multiselect("Filter Final Session Status", options=all_statuses, default=all_statuses, key="gf_status")

        gf4, gf5, gf6, gf7 = st.columns([1.1, 1.3, 1.2, 0.8])
        f_stages = gf4.multiselect("Radar Stage Number", options=[2, 3], default=[2, 3], key="gf_stages")
        f_win_res = gf5.multiselect("Radar Window Evaluation Result", options=all_win_res, default=all_win_res, key="gf_winres")
        f_sensor = gf6.selectbox(
            "Sensor Error Status",
            options=["All Records", "Zero Sensor Errors Only", "With Sensor Errors Only"],
            index=0,
            key="gf_sensor",
        )
        with gf7:
            st.write("")
            if st.button("🔄 Reset Filters", use_container_width=True):
                for k in ["gf_dates", "gf_sids", "gf_status", "gf_stages", "gf_winres", "gf_sensor"]:
                    if k in st.session_state:
                        del st.session_state[k]
                st.rerun()

    # Apply global filters without rerunning simulation or feature extraction
    date_tuple = f_dates if (isinstance(f_dates, tuple) and len(f_dates) == 2) else (min_d, max_d)
    df_s_filt, df_r_filt = apply_global_filters(
        df_s_proc,
        df_r_proc,
        date_tuple,
        f_sessions,
        f_statuses,
        f_stages,
        f_win_res,
        f_sensor,
    )

    # ---------------- 5 PRIMARY NAVIGATION TABS ----------------
    nav_tab = st.radio(
        "PRIMARY ANALYTICS NAVIGATION",
        options=[
            "1. Overview",
            "2. Session Analysis",
            "3. Radar Analysis",
            "4. Stage Analysis",
            "5. Data & Quality",
        ],
        horizontal=True,
        label_visibility="collapsed",
    )
    st.markdown("---")

    if nav_tab.startswith("1."):
        render_tab_overview(df_s_filt, df_r_filt)
    elif nav_tab.startswith("2."):
        render_tab_session_analysis(df_s_filt, df_r_filt)
    elif nav_tab.startswith("3."):
        render_tab_radar_analysis(df_s_filt, df_r_filt, val_rep["has_energy_columns"])
    elif nav_tab.startswith("4."):
        render_tab_stage_analysis(df_s_filt, df_r_filt)
    elif nav_tab.startswith("5."):
        render_tab_data_quality(df_s_filt, df_r_filt, val_rep)


# ==============================================================================
# 10. CLI & STREAMLIT BOOTSTRAP ENTRY POINT
# ==============================================================================

if __name__ == "__main__":
    # Allows running via either `streamlit run app.py` OR `python app.py`
    if os.environ.get("WAKEVERIFY_BOOTSTRAPPED") != "1":
        try:
            from streamlit.runtime.scriptrunner import get_script_run_ctx
            if get_script_run_ctx() is None:
                os.environ["WAKEVERIFY_BOOTSTRAPPED"] = "1"
                from streamlit.web import cli as stcli
                sys.argv = ["streamlit", "run", os.path.abspath(__file__)]
                sys.exit(stcli.main())
        except Exception:
            pass