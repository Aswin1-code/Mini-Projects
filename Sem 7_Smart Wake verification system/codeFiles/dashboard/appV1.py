"""
WakeVerify — Behavioural Wakefulness Verification System
Smart Alarm Analytics Dashboard

Run:
    pip install -r requirements.txt
    streamlit run app.py

CSV schema expected:
    sessions.csv
    radar_windows.csv

This app supports:
    1. Simulation Mode
    2. CSV Upload Mode

Both modes use the same analytics pipeline.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from io import BytesIO
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st


# ============================================================
# APP CONFIGURATION
# ============================================================

st.set_page_config(
    page_title="WakeVerify | Smart Alarm Analytics",
    page_icon="🚗",
    layout="wide",
    initial_sidebar_state="expanded",
)

APP_NAME = "WakeVerify"
APP_SUBTITLE = "Behavioural Wakefulness Verification System"

SESSION_REQUIRED_COLUMNS = [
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

RADAR_REQUIRED_COLUMNS = [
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

SESSION_TIMESTAMP_COLUMNS = [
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

RADAR_TIMESTAMP_COLUMNS = [
    "window_start_time",
    "window_end_time",
]

SESSION_NUMERIC_COLUMNS = [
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

RADAR_NUMERIC_COLUMNS = [
    "stage_number",
    "window_index",
    "valid_sample_count",
    "movement_sample_count",
    "stationary_sample_count",
    "moving_energy_avg",
    "stationary_energy_avg",
    "moving_energy_max",
    "stationary_energy_max",
    "sensor_error_count",
]

STATUS_OPTIONS = ["SUCCESS", "FAILURE", "TIMEOUT", "ABORTED"]
STAGE_OPTIONS = ["Stage 1", "Stage 2", "Stage 3"]


# ============================================================
# THEME / CSS
# ============================================================

st.markdown(
    """
    <style>
    .stApp {
        background: linear-gradient(180deg, #0b1220 0%, #101827 100%);
        color: #e8eef7;
    }
    [data-testid="stSidebar"] {
        background: #101827;
        border-right: 1px solid #25344a;
    }
    [data-testid="stMetric"] {
        background: #172235;
        border: 1px solid #283b54;
        padding: 16px 18px;
        border-radius: 14px;
    }
    div[data-testid="stMetricValue"] {
        color: #f3f7fc;
    }
    div[data-testid="stMetricLabel"] {
        color: #9fb3ca;
    }
    h1, h2, h3 {
        color: #f3f7fc;
    }
    .wv-subtitle {
        color: #9fb3ca;
        font-size: 0.95rem;
        margin-top: -10px;
    }
    .wv-section {
        color: #42c8f5;
        font-weight: 700;
        letter-spacing: 0.04em;
        text-transform: uppercase;
        font-size: 0.78rem;
    }
    .wv-note {
        background: #172235;
        border-left: 4px solid #42c8f5;
        border-radius: 8px;
        padding: 12px 16px;
        color: #c8d6e8;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# ============================================================
# UTILITY FUNCTIONS
# ============================================================

def safe_numeric(df: pd.DataFrame, columns: List[str]) -> pd.DataFrame:
    """Convert listed columns to numeric, preserving missing values as NaN."""
    out = df.copy()
    for col in columns:
        if col in out.columns:
            out[col] = pd.to_numeric(out[col], errors="coerce")
    return out


def safe_datetime(df: pd.DataFrame, columns: List[str]) -> pd.DataFrame:
    """Parse timestamp columns into pandas datetimes."""
    out = df.copy()
    for col in columns:
        if col in out.columns:
            out[col] = pd.to_datetime(out[col], errors="coerce")
    return out


def normalize_text_columns(df: pd.DataFrame, columns: List[str]) -> pd.DataFrame:
    out = df.copy()
    for col in columns:
        if col in out.columns:
            out[col] = out[col].astype("string").str.strip()
    return out


def seconds_between(end_series: pd.Series, start_series: pd.Series) -> pd.Series:
    """Calculate non-negative durations in seconds; invalid pairs remain NaN."""
    seconds = (end_series - start_series).dt.total_seconds()
    return seconds.where(seconds >= 0)


def pct(numerator, denominator):
    """Safe percentage calculation."""
    denominator = pd.to_numeric(denominator, errors="coerce")
    numerator = pd.to_numeric(numerator, errors="coerce")
    result = (numerator / denominator) * 100
    return result.where(denominator > 0)


def fmt_seconds(value) -> str:
    if pd.isna(value):
        return "—"
    value = max(0, int(round(float(value))))
    hours, remainder = divmod(value, 3600)
    minutes, seconds = divmod(remainder, 60)
    if hours:
        return f"{hours}h {minutes}m"
    if minutes:
        return f"{minutes}m {seconds}s"
    return f"{seconds}s"


def to_csv_bytes(df: pd.DataFrame) -> bytes:
    """Export DataFrame as UTF-8 CSV."""
    return df.to_csv(index=False).encode("utf-8")


def make_download_name(prefix: str, extension: str = "csv") -> str:
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return f"{prefix}_{stamp}.{extension}"


def show_validation_messages(messages: List[Tuple[str, str]]) -> None:
    """Display validation messages. Tuples are (level, message)."""
    for level, message in messages:
        if level == "error":
            st.error(message)
        elif level == "warning":
            st.warning(message)
        else:
            st.info(message)


# ============================================================
# DATA VALIDATION
# ============================================================

def validate_and_prepare(
    sessions_raw: pd.DataFrame,
    radar_raw: pd.DataFrame,
) -> Tuple[pd.DataFrame, pd.DataFrame, List[Tuple[str, str]], Dict[str, int]]:
    """
    Validate schemas, convert types, and produce quality diagnostics.

    Missing required columns are blocking errors.
    Data-quality warnings are reported, but rows are not silently deleted.
    """
    messages: List[Tuple[str, str]] = []
    quality: Dict[str, int] = {}

    sessions = sessions_raw.copy()
    radar = radar_raw.copy()

    missing_session_cols = [c for c in SESSION_REQUIRED_COLUMNS if c not in sessions.columns]
    missing_radar_cols = [c for c in RADAR_REQUIRED_COLUMNS if c not in radar.columns]

    if missing_session_cols:
        messages.append(
            ("error", "sessions.csv is missing required columns: " + ", ".join(missing_session_cols))
        )
    if missing_radar_cols:
        messages.append(
            ("error", "radar_windows.csv is missing required columns: " + ", ".join(missing_radar_cols))
        )

    quality["session_rows_uploaded"] = len(sessions)
    quality["radar_rows_uploaded"] = len(radar)
    quality["missing_session_columns"] = len(missing_session_cols)
    quality["missing_radar_columns"] = len(missing_radar_cols)

    # Stop type conversions if required schemas are not present.
    if missing_session_cols or missing_radar_cols:
        return sessions, radar, messages, quality

    sessions = safe_datetime(sessions, SESSION_TIMESTAMP_COLUMNS)
    radar = safe_datetime(radar, RADAR_TIMESTAMP_COLUMNS)

    sessions = safe_numeric(sessions, SESSION_NUMERIC_COLUMNS)
    radar = safe_numeric(radar, RADAR_NUMERIC_COLUMNS)

    sessions = normalize_text_columns(
        sessions, ["session_id", "final_status", "failure_stage", "failure_reason"]
    )
    radar = normalize_text_columns(radar, ["session_id", "window_result"])

    # Normalize categorical labels.
    sessions["final_status"] = sessions["final_status"].str.upper()
    sessions["failure_stage"] = sessions["failure_stage"].str.upper()
    radar["window_result"] = radar["window_result"].str.upper()

    # Required key checks.
    missing_session_id = int(sessions["session_id"].isna().sum() + (sessions["session_id"] == "").sum())
    missing_radar_session_id = int(radar["session_id"].isna().sum() + (radar["session_id"] == "").sum())
    quality["missing_session_id_rows"] = missing_session_id
    quality["missing_radar_session_id_rows"] = missing_radar_session_id

    if missing_session_id:
        messages.append(("warning", f"{missing_session_id} session row(s) have missing session_id."))
    if missing_radar_session_id:
        messages.append(("warning", f"{missing_radar_session_id} radar row(s) have missing session_id."))

    # Duplicate session IDs.
    duplicate_session_ids = int(sessions["session_id"].duplicated(keep=False).sum())
    quality["duplicate_session_id_rows"] = duplicate_session_ids
    if duplicate_session_ids:
        messages.append(
            ("warning", f"{duplicate_session_ids} session row(s) participate in duplicate session_id values.")
        )

    # Unknown statuses.
    unknown_status = int((~sessions["final_status"].isin(STATUS_OPTIONS) & sessions["final_status"].notna()).sum())
    quality["unknown_status_rows"] = unknown_status
    if unknown_status:
        messages.append(("warning", f"{unknown_status} session row(s) contain an unrecognized final_status."))

    # Timestamp errors.
    session_timestamp_invalid = int(sessions[SESSION_TIMESTAMP_COLUMNS].isna().sum().sum())
    radar_timestamp_invalid = int(radar[RADAR_TIMESTAMP_COLUMNS].isna().sum().sum())
    quality["invalid_session_timestamp_cells"] = session_timestamp_invalid
    quality["invalid_radar_timestamp_cells"] = radar_timestamp_invalid

    if session_timestamp_invalid:
        messages.append(
            ("warning", f"{session_timestamp_invalid} session timestamp cell(s) are missing or invalid.")
        )
    if radar_timestamp_invalid:
        messages.append(
            ("warning", f"{radar_timestamp_invalid} radar timestamp cell(s) are missing or invalid.")
        )

    # Numeric errors: non-empty original values that became NaN.
    session_numeric_errors = 0
    for col in SESSION_NUMERIC_COLUMNS:
        if col in sessions_raw.columns:
            original_nonempty = sessions_raw[col].notna() & (sessions_raw[col].astype(str).str.strip() != "")
            session_numeric_errors += int((original_nonempty & sessions[col].isna()).sum())

    radar_numeric_errors = 0
    for col in RADAR_NUMERIC_COLUMNS:
        if col in radar_raw.columns:
            original_nonempty = radar_raw[col].notna() & (radar_raw[col].astype(str).str.strip() != "")
            radar_numeric_errors += int((original_nonempty & radar[col].isna()).sum())

    quality["invalid_session_numeric_cells"] = session_numeric_errors
    quality["invalid_radar_numeric_cells"] = radar_numeric_errors
    if session_numeric_errors:
        messages.append(("warning", f"{session_numeric_errors} session numeric cell(s) could not be parsed."))
    if radar_numeric_errors:
        messages.append(("warning", f"{radar_numeric_errors} radar numeric cell(s) could not be parsed."))

    # Radar records with no corresponding session.
    valid_session_ids = set(sessions["session_id"].dropna().astype(str))
    radar_ids = set(radar["session_id"].dropna().astype(str))
    unmatched_ids = radar_ids - valid_session_ids
    unmatched_radar_rows = int(radar["session_id"].astype(str).isin(unmatched_ids).sum())
    quality["unmatched_radar_rows"] = unmatched_radar_rows
    quality["unmatched_radar_session_ids"] = len(unmatched_ids)
    if unmatched_radar_rows:
        messages.append(
            ("warning", f"{unmatched_radar_rows} radar row(s) reference session IDs absent from sessions.csv.")
        )

    # Invalid stage values.
    invalid_stage = int((~radar["stage_number"].isin([2, 3]) & radar["stage_number"].notna()).sum())
    quality["invalid_radar_stage_rows"] = invalid_stage
    if invalid_stage:
        messages.append(("warning", f"{invalid_stage} radar row(s) have stage_number other than 2 or 3."))

    # Negative counts / sample-count inconsistencies.
    count_cols = [
        "valid_sample_count", "movement_sample_count",
        "stationary_sample_count", "sensor_error_count"
    ]
    negative_count_rows = 0
    for col in count_cols:
        negative_count_rows += int((radar[col] < 0).sum())
    quality["negative_radar_count_cells"] = negative_count_rows
    if negative_count_rows:
        messages.append(("warning", f"{negative_count_rows} radar count cell(s) contain negative values."))

    over_sample_rows = int(
        (
            (radar["movement_sample_count"] > radar["valid_sample_count"])
            | (radar["stationary_sample_count"] > radar["valid_sample_count"])
        ).sum()
    )
    quality["sample_count_exceeds_valid_rows"] = over_sample_rows
    if over_sample_rows:
        messages.append(
            ("warning", f"{over_sample_rows} radar row(s) have movement or stationary counts exceeding valid samples.")
        )

    # Timestamp order.
    bad_radar_time_order = int(
        (
            radar["window_end_time"].notna()
            & radar["window_start_time"].notna()
            & (radar["window_end_time"] < radar["window_start_time"])
        ).sum()
    )
    quality["bad_radar_time_order_rows"] = bad_radar_time_order
    if bad_radar_time_order:
        messages.append(("warning", f"{bad_radar_time_order} radar row(s) have end time before start time."))

    # Duplicate radar keys.
    radar_key_cols = ["session_id", "stage_number", "window_index"]
    duplicate_radar_rows = int(radar.duplicated(subset=radar_key_cols, keep=False).sum())
    quality["duplicate_radar_key_rows"] = duplicate_radar_rows
    if duplicate_radar_rows:
        messages.append(
            ("warning", f"{duplicate_radar_rows} radar row(s) have duplicate session/stage/window keys.")
        )

    if not messages:
        messages.append(("success", "Both datasets passed validation without detected issues."))

    return sessions, radar, messages, quality


# ============================================================
# FEATURE ENGINEERING
# ============================================================

def build_features(
    sessions: pd.DataFrame,
    radar: pd.DataFrame,
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    Derive features once after Start Analysis.

    Returns:
        session_features
        radar_features
        merged_session_radar_summary
    """
    s = sessions.copy()
    r = radar.copy()

    # Stage durations from timestamps.
    for stage in [1, 2, 3]:
        start_col = f"stage{stage}_start_time"
        end_col = f"stage{stage}_end_time"
        s[f"stage{stage}_duration_sec"] = seconds_between(s[end_col], s[start_col])

    # Alarm timing features.
    s["alarm_response_sec"] = seconds_between(s["alarm_off_time"], s["alarm_ring_start_time"])
    s["scheduled_to_ring_sec"] = seconds_between(s["alarm_ring_start_time"], s["alarm_set_time"])
    s["scheduled_to_alarm_off_sec"] = seconds_between(s["alarm_off_time"], s["alarm_set_time"])

    # Total verification duration: Stage 1 start through the last completed stage end.
    stage_end_cols = ["stage1_end_time", "stage2_end_time", "stage3_end_time"]
    s["verification_start_time_derived"] = s[
        ["stage1_start_time", "stage2_start_time", "stage3_start_time"]
    ].min(axis=1)

    def last_valid_timestamp(row):
        values = [row[col] for col in stage_end_cols if pd.notna(row[col])]
        return max(values) if values else pd.NaT

    s["verification_end_time_derived"] = s.apply(last_valid_timestamp, axis=1)
    s["verification_duration_sec"] = seconds_between(
        s["verification_end_time_derived"], s["verification_start_time_derived"]
    )

    # Stage 1 challenge success percentage.
    s["pattern_total_count"] = s["pattern_success_count"].fillna(0) + s["pattern_failure_count"].fillna(0)
    s["pattern_success_rate_pct"] = pct(s["pattern_success_count"], s["pattern_total_count"])

    # Stage-level completion success rate.
    for stage in [1, 2, 3]:
        pass_col = f"stage{stage}_pass_count"
        fail_col = f"stage{stage}_fail_count"
        total_col = f"stage{stage}_total_count"
        rate_col = f"stage{stage}_success_rate_pct"
        s[total_col] = s[pass_col].fillna(0) + s[fail_col].fillna(0)
        s[rate_col] = pct(s[pass_col], s[total_col])

    # Radar derived features.
    r["window_duration_sec_derived"] = seconds_between(r["window_end_time"], r["window_start_time"])
    r["movement_pct"] = pct(r["movement_sample_count"], r["valid_sample_count"])
    r["stationary_pct"] = pct(r["stationary_sample_count"], r["valid_sample_count"])

    # Merge radar summary by session and stage.
    if not r.empty:
        radar_summary = (
            r.groupby(["session_id", "stage_number"], dropna=False)
            .agg(
                radar_window_count=("window_index", "count"),
                radar_valid_samples=("valid_sample_count", "sum"),
                radar_movement_samples=("movement_sample_count", "sum"),
                radar_stationary_samples=("stationary_sample_count", "sum"),
                radar_movement_energy_avg=("moving_energy_avg", "mean"),
                radar_stationary_energy_avg=("stationary_energy_avg", "mean"),
                radar_movement_energy_max=("moving_energy_max", "max"),
                radar_stationary_energy_max=("stationary_energy_max", "max"),
                radar_sensor_error_count=("sensor_error_count", "sum"),
                radar_window_pass_count=("window_result", lambda x: (x == "PASS").sum()),
                radar_window_fail_count=("window_result", lambda x: (x == "FAIL").sum()),
            )
            .reset_index()
        )
        radar_summary["radar_movement_pct"] = pct(
            radar_summary["radar_movement_samples"], radar_summary["radar_valid_samples"]
        )
        radar_summary["radar_stationary_pct"] = pct(
            radar_summary["radar_stationary_samples"], radar_summary["radar_valid_samples"]
        )
    else:
        radar_summary = pd.DataFrame(
            columns=[
                "session_id", "stage_number", "radar_window_count", "radar_valid_samples",
                "radar_movement_samples", "radar_stationary_samples",
                "radar_movement_energy_avg", "radar_stationary_energy_avg",
                "radar_movement_energy_max", "radar_stationary_energy_max",
                "radar_sensor_error_count", "radar_window_pass_count",
                "radar_window_fail_count", "radar_movement_pct", "radar_stationary_pct"
            ]
        )

    return s, r, radar_summary


# ============================================================
# SIMULATION DATA GENERATOR
# ============================================================

def generate_simulation_data(
    n_sessions: int = 30,
    days: int = 7,
    target_success_pct: int = 80,
    include_sensor_errors: bool = True,
    seed: int = 42,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Generate internally consistent sample data for dashboard testing."""
    rng = np.random.default_rng(seed)

    n_sessions = max(1, int(n_sessions))
    days = max(1, int(days))
    success_probability = np.clip(target_success_pct / 100.0, 0.05, 0.98)

    end_time = datetime.now().replace(microsecond=0)
    start_time = end_time - timedelta(days=days - 1)

    session_rows = []
    radar_rows = []

    for i in range(n_sessions):
        # Spread sessions over the selected time range.
        offset_seconds = int(rng.integers(0, max(1, days * 24 * 3600)))
        scheduled = start_time + timedelta(seconds=offset_seconds)

        # Keep typical alarm times around early morning, with some variation.
        scheduled = scheduled.replace(
            hour=int(rng.choice([5, 6, 7])),
            minute=int(rng.integers(0, 60)),
            second=0,
        )

        ring_start = scheduled + timedelta(seconds=int(rng.integers(0, 15)))
        alarm_off = ring_start + timedelta(seconds=int(rng.integers(20, 180)))

        s1_start = alarm_off + timedelta(seconds=int(rng.integers(5, 30)))
        s1_duration = int(rng.integers(30, 180))
        s1_end = s1_start + timedelta(seconds=s1_duration)

        pattern_total = int(rng.integers(1, 6))
        pattern_fail = int(rng.integers(0, min(3, pattern_total)))
        pattern_success = pattern_total - pattern_fail

        # Each session has a plausible chance of completing each stage.
        session_success = bool(rng.random() < success_probability)
        stage1_pass = 1 if (session_success or rng.random() < 0.75) else 0
        stage1_fail = 0 if stage1_pass else 1

        s2_start = s1_end + timedelta(seconds=int(rng.integers(10, 60)))
        s2_windows = int(rng.integers(1, 4))
        s2_window_duration = int(rng.choice([300, 600]))
        s2_duration = s2_windows * s2_window_duration
        s2_end = s2_start + timedelta(seconds=s2_duration)

        stage2_pass_count = 0
        stage2_fail_count = 0

        for w in range(s2_windows):
            w_start = s2_start + timedelta(seconds=w * s2_window_duration)
            w_end = w_start + timedelta(seconds=s2_window_duration)
            valid_samples = max(1, int(s2_window_duration * rng.uniform(0.92, 1.0)))

            movement = int(rng.uniform(0.05, 0.35) * valid_samples)
            stationary = int(rng.uniform(0.35, 0.75) * valid_samples)

            window_pass = bool(rng.random() < (0.85 if session_success else 0.55))
            stage2_pass_count += int(window_pass)
            stage2_fail_count += int(not window_pass)

            error_count = int(rng.choice([0, 0, 0, 1, 2])) if include_sensor_errors else 0

            radar_rows.append(
                {
                    "session_id": f"S{(i + 1):04d}",
                    "stage_number": 2,
                    "window_index": w + 1,
                    "window_start_time": w_start,
                    "window_end_time": w_end,
                    "valid_sample_count": valid_samples,
                    "movement_sample_count": movement,
                    "stationary_sample_count": stationary,
                    "moving_energy_avg": round(float(rng.uniform(20, 80)), 2),
                    "stationary_energy_avg": round(float(rng.uniform(10, 70)), 2),
                    "moving_energy_max": round(float(rng.uniform(60, 100)), 2),
                    "stationary_energy_max": round(float(rng.uniform(40, 95)), 2),
                    "window_result": "PASS" if window_pass else "FAIL",
                    "sensor_error_count": error_count,
                }
            )

        s3_start = s2_end + timedelta(seconds=int(rng.integers(10, 90)))
        s3_duration = int(rng.integers(900, 2400))
        s3_end = s3_start + timedelta(seconds=s3_duration)

        s3_windows = int(rng.integers(1, 4))
        # Split the longer Stage 3 period into evaluation windows.
        base_window = max(300, s3_duration // s3_windows)
        stage3_pass_count = 0
        stage3_fail_count = 0

        for w in range(s3_windows):
            w_start = s3_start + timedelta(seconds=w * base_window)
            w_end = min(w_start + timedelta(seconds=base_window), s3_end)
            actual_duration = max(1, int((w_end - w_start).total_seconds()))
            valid_samples = max(1, int(actual_duration * rng.uniform(0.90, 1.0)))

            movement = int(rng.uniform(0.03, 0.25) * valid_samples)
            stationary = int(rng.uniform(0.45, 0.85) * valid_samples)

            window_pass = bool(rng.random() < (0.90 if session_success else 0.60))
            stage3_pass_count += int(window_pass)
            stage3_fail_count += int(not window_pass)

            error_count = int(rng.choice([0, 0, 0, 1, 2])) if include_sensor_errors else 0

            radar_rows.append(
                {
                    "session_id": f"S{(i + 1):04d}",
                    "stage_number": 3,
                    "window_index": w + 1,
                    "window_start_time": w_start,
                    "window_end_time": w_end,
                    "valid_sample_count": valid_samples,
                    "movement_sample_count": movement,
                    "stationary_sample_count": stationary,
                    "moving_energy_avg": round(float(rng.uniform(15, 75)), 2),
                    "stationary_energy_avg": round(float(rng.uniform(15, 75)), 2),
                    "moving_energy_max": round(float(rng.uniform(55, 100)), 2),
                    "stationary_energy_max": round(float(rng.uniform(45, 100)), 2),
                    "window_result": "PASS" if window_pass else "FAIL",
                    "sensor_error_count": error_count,
                }
            )

        stage3_pass = int(stage3_fail_count == 0 and stage3_pass_count > 0)
        stage3_fail = int(not stage3_pass)

        # Overall outcome is based on session success and required stage outcomes.
        final_success = session_success and stage1_pass == 1 and stage3_pass == 1
        if final_success:
            final_status = "SUCCESS"
            failure_stage = ""
            failure_reason = ""
        else:
            # Pick a failure reason consistent with the simulated outcomes.
            if stage1_fail:
                failure_stage = "STAGE 1"
                failure_reason = "Challenge or environmental verification failed"
            elif stage2_fail_count > 0 and not session_success:
                failure_stage = "STAGE 2"
                failure_reason = "Radar evaluation window failed"
            elif stage3_fail:
                failure_stage = "STAGE 3"
                failure_reason = "Extended sensor verification failed"
            else:
                failure_stage = "STAGE 2"
                failure_reason = "Verification criteria not satisfied"
            final_status = "FAILURE"

        stage2_sensor_errors = sum(
            row["sensor_error_count"]
            for row in radar_rows
            if row["session_id"] == f"S{(i + 1):04d}" and row["stage_number"] == 2
        )
        stage3_sensor_errors = sum(
            row["sensor_error_count"]
            for row in radar_rows
            if row["session_id"] == f"S{(i + 1):04d}" and row["stage_number"] == 3
        )

        session_rows.append(
            {
                "session_id": f"S{(i + 1):04d}",
                "alarm_set_time": scheduled,
                "alarm_ring_start_time": ring_start,
                "alarm_off_time": alarm_off,
                "stage1_start_time": s1_start,
                "stage1_end_time": s1_end,
                "pattern_success_count": pattern_success,
                "pattern_failure_count": pattern_fail,
                "stage1_pass_count": stage1_pass,
                "stage1_fail_count": stage1_fail,
                "stage2_start_time": s2_start,
                "stage2_end_time": s2_end,
                "stage2_pass_count": stage2_pass_count,
                "stage2_fail_count": stage2_fail_count,
                "stage2_sensor_error_count": stage2_sensor_errors,
                "stage3_start_time": s3_start,
                "stage3_end_time": s3_end,
                "stage3_pass_count": stage3_pass_count,
                "stage3_fail_count": stage3_fail_count,
                "stage3_sensor_error_count": stage3_sensor_errors,
                "final_status": final_status,
                "failure_stage": failure_stage,
                "failure_reason": failure_reason,
            }
        )

    sessions_df = pd.DataFrame(session_rows)
    radar_df = pd.DataFrame(radar_rows)

    # Keep the expected schema/order.
    sessions_df = sessions_df[SESSION_REQUIRED_COLUMNS]
    radar_df = radar_df[RADAR_REQUIRED_COLUMNS]

    return sessions_df, radar_df


# ============================================================
# PLOT HELPERS
# ============================================================

PLOT_TEMPLATE = "plotly_dark"


def style_fig(fig, height=350):
    fig.update_layout(
        template=PLOT_TEMPLATE,
        height=height,
        margin=dict(l=20, r=20, t=45, b=20),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#dce7f5"),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
    )
    return fig


def empty_chart_message(title: str):
    st.info(f"No data available for **{title}** with the current filters.")


def kpi_row(metrics: List[Tuple[str, str, str | None]]):
    cols = st.columns(len(metrics))
    for col, (label, value, delta) in zip(cols, metrics):
        col.metric(label, value, delta=delta)


# ============================================================
# SESSION STATE
# ============================================================

if "analysis_ready" not in st.session_state:
    st.session_state.analysis_ready = False
if "session_features" not in st.session_state:
    st.session_state.session_features = None
if "radar_features" not in st.session_state:
    st.session_state.radar_features = None
if "radar_summary" not in st.session_state:
    st.session_state.radar_summary = None
if "raw_sessions" not in st.session_state:
    st.session_state.raw_sessions = None
if "raw_radar" not in st.session_state:
    st.session_state.raw_radar = None
if "source_mode" not in st.session_state:
    st.session_state.source_mode = "Simulation Mode"
if "quality_messages" not in st.session_state:
    st.session_state.quality_messages = []
if "quality_stats" not in st.session_state:
    st.session_state.quality_stats = {}


# ============================================================
# SIDEBAR
# ============================================================

with st.sidebar:
    st.markdown(f"# 🚗 {APP_NAME}")
    st.markdown(f"<div class='wv-subtitle'>{APP_SUBTITLE}</div>", unsafe_allow_html=True)
    st.divider()

    st.markdown("### Operating Mode")
    mode = st.radio(
        "Choose data source",
        ["Simulation Mode", "CSV Upload Mode"],
        index=0 if st.session_state.source_mode == "Simulation Mode" else 1,
        help="Simulation creates synthetic records. CSV Upload analyzes your ESP32 records.",
    )
    st.session_state.source_mode = mode

    st.divider()

    sessions_input = None
    radar_input = None
    start_analysis = False

    if mode == "Simulation Mode":
        st.markdown("### Simulation Settings")
        sim_sessions = st.slider("Number of sessions", min_value=5, max_value=200, value=30, step=5)
        sim_days = st.slider("Simulation period (days)", min_value=1, max_value=30, value=7)
        sim_success = st.slider("Target session success probability (%)", min_value=10, max_value=95, value=80, step=5)
        sim_errors = st.toggle("Include simulated sensor errors", value=True)
        sim_seed = st.number_input("Random seed", min_value=0, max_value=999999, value=42, step=1)
        st.caption("Same seed + settings produce repeatable simulation data.")
        start_analysis = st.button("▶ Start Analysis", type="primary", use_container_width=True)

    else:
        st.markdown("### Upload CSV Files")
        sessions_upload = st.file_uploader(
            "Upload sessions.csv",
            type=["csv"],
            key="sessions_upload",
            help="Session-level alarm and stage summary.",
        )
        radar_upload = st.file_uploader(
            "Upload radar_windows.csv",
            type=["csv"],
            key="radar_upload",
            help="One row per radar evaluation window.",
        )

        if sessions_upload is not None:
            try:
                sessions_input = pd.read_csv(sessions_upload)
                st.success(f"sessions.csv loaded: {len(sessions_input)} rows")
            except Exception as exc:
                st.error(f"Could not read sessions.csv: {exc}")

        if radar_upload is not None:
            try:
                radar_input = pd.read_csv(radar_upload)
                st.success(f"radar_windows.csv loaded: {len(radar_input)} rows")
            except Exception as exc:
                st.error(f"Could not read radar_windows.csv: {exc}")

        upload_ready = sessions_input is not None and radar_input is not None
        start_analysis = st.button(
            "▶ Start Analysis",
            type="primary",
            use_container_width=True,
            disabled=not upload_ready,
        )
        if not upload_ready:
            st.caption("Upload both CSV files before starting analysis.")

    st.divider()
    st.markdown("### Data Status")
    if st.session_state.analysis_ready:
        st.success(f"Analysis ready · {st.session_state.source_mode}")
        if st.session_state.session_features is not None:
            st.caption(f"{len(st.session_state.session_features)} sessions analyzed")
    else:
        st.info("Waiting for data analysis")

    st.caption("WakeVerify • Smart Alarm Analytics")


# ============================================================
# START ANALYSIS ACTION
# ============================================================

if start_analysis:
    try:
        if mode == "Simulation Mode":
            sessions_input, radar_input = generate_simulation_data(
                n_sessions=sim_sessions,
                days=sim_days,
                target_success_pct=sim_success,
                include_sensor_errors=sim_errors,
                seed=int(sim_seed),
            )

        if sessions_input is None or radar_input is None:
            st.error("Both datasets are required.")
        else:
            prepared_sessions, prepared_radar, messages, quality_stats = validate_and_prepare(
                sessions_input, radar_input
            )

            blocking_error = any(level == "error" for level, _ in messages)
            if blocking_error:
                st.session_state.analysis_ready = False
                st.session_state.quality_messages = messages
                st.session_state.quality_stats = quality_stats
                st.error("Analysis could not start because required columns are missing.")
            else:
                session_features, radar_features, radar_summary = build_features(
                    prepared_sessions, prepared_radar
                )

                st.session_state.raw_sessions = prepared_sessions
                st.session_state.raw_radar = prepared_radar
                st.session_state.session_features = session_features
                st.session_state.radar_features = radar_features
                st.session_state.radar_summary = radar_summary
                st.session_state.quality_messages = messages
                st.session_state.quality_stats = quality_stats
                st.session_state.source_mode = mode
                st.session_state.analysis_ready = True

                st.success("Analysis completed. Dashboard data is ready.")
    except Exception as exc:
        st.session_state.analysis_ready = False
        st.error(f"Analysis failed: {exc}")


# ============================================================
# HEADER
# ============================================================

st.title("🚗 WakeVerify")
st.markdown(
    "<div class='wv-subtitle'>Smart Alarm Analytics • Session performance • Radar activity • Stage verification</div>",
    unsafe_allow_html=True,
)
st.write("")


# ============================================================
# MAIN DASHBOARD
# ============================================================

if not st.session_state.analysis_ready:
    st.markdown(
        """
        <div class="wv-note">
        <b>Welcome to WakeVerify.</b><br>
        Choose <b>Simulation Mode</b> to test the dashboard with generated data, or
        <b>CSV Upload Mode</b> to analyze your ESP32 session and radar-window files.
        Upload/configure your data in the sidebar and press <b>Start Analysis</b>.
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.subheader("Dashboard modules")
    cols = st.columns(5)
    module_info = [
        ("📊", "Overview", "Overall system performance"),
        ("⏱️", "Session Analysis", "Alarm and verification timing"),
        ("📡", "Radar Analysis", "Movement and stationary activity"),
        ("🧩", "Stage Analysis", "Stage-wise comparison"),
        ("🗃️", "Data & Quality", "Records and validation"),
    ]
    for col, (emoji, title, desc) in zip(cols, module_info):
        with col:
            st.markdown(f"### {emoji}")
            st.markdown(f"**{title}**")
            st.caption(desc)

    st.stop()


# Pull analyzed data from state. Feature calculations happen only at Start Analysis.
sessions = st.session_state.session_features.copy()
radar = st.session_state.radar_features.copy()
radar_summary = st.session_state.radar_summary.copy()
raw_sessions = st.session_state.raw_sessions.copy()
raw_radar = st.session_state.raw_radar.copy()


# ============================================================
# GLOBAL FILTERS
# ============================================================

with st.expander("🔎 Global Filters", expanded=False):
    filter_cols = st.columns([1.3, 1.3, 1.2, 1.2, 1.0])

    date_min = sessions["alarm_set_time"].min()
    date_max = sessions["alarm_set_time"].max()

    if pd.notna(date_min) and pd.notna(date_max):
        date_range = filter_cols[0].date_input(
            "Alarm date range",
            value=(date_min.date(), date_max.date()),
            min_value=date_min.date(),
            max_value=date_max.date(),
        )
    else:
        date_range = None

    status_values = sorted(sessions["final_status"].dropna().astype(str).unique().tolist())
    selected_statuses = filter_cols[1].multiselect(
        "Final status",
        options=status_values,
        default=status_values,
    )

    selected_session_ids = filter_cols[2].multiselect(
        "Session ID",
        options=sorted(sessions["session_id"].dropna().astype(str).unique().tolist()),
        default=[],
        help="Leave empty to include all sessions.",
    )

    selected_stages = filter_cols[3].multiselect(
        "Radar stages",
        options=[2, 3],
        default=[2, 3],
        format_func=lambda x: f"Stage {x}",
    )

    show_failed_only = filter_cols[4].checkbox("Failed sessions only", value=False)

# Apply session filters.
filtered_sessions = sessions.copy()

if date_range and len(date_range) == 2:
    start_date, end_date = date_range
    filtered_sessions = filtered_sessions[
        filtered_sessions["alarm_set_time"].dt.date.between(start_date, end_date)
    ]

if selected_statuses:
    filtered_sessions = filtered_sessions[filtered_sessions["final_status"].isin(selected_statuses)]
else:
    filtered_sessions = filtered_sessions.iloc[0:0]

if selected_session_ids:
    filtered_sessions = filtered_sessions[filtered_sessions["session_id"].astype(str).isin(selected_session_ids)]

if show_failed_only:
    filtered_sessions = filtered_sessions[filtered_sessions["final_status"] == "FAILURE"]

filtered_ids = set(filtered_sessions["session_id"].dropna().astype(str))

filtered_radar = radar[radar["session_id"].astype(str).isin(filtered_ids)].copy()
if selected_stages:
    filtered_radar = filtered_radar[filtered_radar["stage_number"].isin(selected_stages)]
else:
    filtered_radar = filtered_radar.iloc[0:0]

filtered_radar_summary = radar_summary[
    radar_summary["session_id"].astype(str).isin(filtered_ids)
].copy()
if selected_stages:
    filtered_radar_summary = filtered_radar_summary[
        filtered_radar_summary["stage_number"].isin(selected_stages)
    ]


# ============================================================
# TABS
# ============================================================

tab_overview, tab_sessions, tab_radar, tab_stages, tab_quality = st.tabs(
    ["📊 Overview", "⏱️ Session Analysis", "📡 Radar Analysis", "🧩 Stage Analysis", "🗃️ Data & Quality"]
)


# ============================================================
# TAB 1 — OVERVIEW
# ============================================================

with tab_overview:
    st.markdown("<div class='wv-section'>System overview</div>", unsafe_allow_html=True)
    st.subheader("Alarm Session Performance")

    total_sessions = len(filtered_sessions)
    successful_sessions = int((filtered_sessions["final_status"] == "SUCCESS").sum())
    failed_sessions = int((filtered_sessions["final_status"] == "FAILURE").sum())
    timeout_sessions = int((filtered_sessions["final_status"] == "TIMEOUT").sum())
    aborted_sessions = int((filtered_sessions["final_status"] == "ABORTED").sum())

    eligible = filtered_sessions["final_status"].isin(["SUCCESS", "FAILURE"]).sum()
    overall_success_rate = (
        successful_sessions / eligible * 100 if eligible else np.nan
    )

    avg_verification = filtered_sessions["verification_duration_sec"].mean()
    avg_wake_delay = filtered_sessions["scheduled_to_alarm_off_sec"].mean()
    sensor_errors = int(
        filtered_sessions["stage2_sensor_error_count"].fillna(0).sum()
        + filtered_sessions["stage3_sensor_error_count"].fillna(0).sum()
    )

    kpi_row(
        [
            ("Total Sessions", f"{total_sessions:,}", None),
            ("Successful Sessions", f"{successful_sessions:,}", None),
            ("Overall Success Rate", f"{overall_success_rate:.1f}%" if pd.notna(overall_success_rate) else "—", None),
            ("Avg Verification Time", fmt_seconds(avg_verification), None),
            ("Avg Alarm-to-Off Delay", fmt_seconds(avg_wake_delay), None),
            ("Sensor Error Count", f"{sensor_errors:,}", None),
        ]
    )

    st.write("")
    left, right = st.columns(2)

    with left:
        st.markdown("#### Session Outcome Distribution")
        if not filtered_sessions.empty:
            outcome_df = (
                filtered_sessions["final_status"]
                .fillna("UNKNOWN")
                .value_counts()
                .rename_axis("Outcome")
                .reset_index(name="Sessions")
            )
            fig = px.pie(
                outcome_df,
                names="Outcome",
                values="Sessions",
                hole=0.55,
                title="",
                color="Outcome",
                color_discrete_map={
                    "SUCCESS": "#21c58e",
                    "FAILURE": "#ef5350",
                    "TIMEOUT": "#f5a623",
                    "ABORTED": "#8b9bb4",
                    "UNKNOWN": "#65758b",
                },
            )
            st.plotly_chart(style_fig(fig, 360), use_container_width=True)
        else:
            empty_chart_message("session outcome distribution")

    with right:
        st.markdown("#### Session Success Trend")
        trend = filtered_sessions.dropna(subset=["alarm_set_time"]).copy()
        if not trend.empty:
            trend["date"] = trend["alarm_set_time"].dt.date
            daily = (
                trend.groupby("date")
                .agg(
                    sessions=("session_id", "count"),
                    successes=("final_status", lambda x: (x == "SUCCESS").sum()),
                    eligible=("final_status", lambda x: x.isin(["SUCCESS", "FAILURE"]).sum()),
                )
                .reset_index()
            )
            daily["success_rate_pct"] = pct(daily["successes"], daily["eligible"])
            fig = px.line(
                daily,
                x="date",
                y="success_rate_pct",
                markers=True,
                title="",
                labels={"date": "Date", "success_rate_pct": "Success rate (%)"},
            )
            fig.update_yaxes(range=[0, 100])
            st.plotly_chart(style_fig(fig, 360), use_container_width=True)
        else:
            empty_chart_message("session success trend")

    left, right = st.columns(2)
    with left:
        st.markdown("#### Stage Duration Comparison")
        duration_cols = ["stage1_duration_sec", "stage2_duration_sec", "stage3_duration_sec"]
        duration_labels = ["Stage 1", "Stage 2", "Stage 3"]
        duration_values = [filtered_sessions[c].mean() for c in duration_cols]
        duration_df = pd.DataFrame({"Stage": duration_labels, "Average duration (sec)": duration_values})
        fig = px.bar(
            duration_df,
            x="Stage",
            y="Average duration (sec)",
            color="Stage",
            title="",
            text_auto=".0f",
        )
        st.plotly_chart(style_fig(fig, 330), use_container_width=True)

    with right:
        st.markdown("#### Recent Sessions")
        recent = filtered_sessions.sort_values("alarm_set_time", ascending=False).head(10)
        display_cols = [
            "session_id", "alarm_set_time", "final_status",
            "stage1_duration_sec", "stage2_duration_sec", "stage3_duration_sec"
        ]
        st.dataframe(
            recent[display_cols].rename(
                columns={
                    "session_id": "Session",
                    "alarm_set_time": "Alarm time",
                    "final_status": "Outcome",
                    "stage1_duration_sec": "Stage 1 (s)",
                    "stage2_duration_sec": "Stage 2 (s)",
                    "stage3_duration_sec": "Stage 3 (s)",
                }
            ),
            use_container_width=True,
            hide_index=True,
        )


# ============================================================
# TAB 2 — SESSION ANALYSIS
# ============================================================

with tab_sessions:
    st.markdown("<div class='wv-section'>Session-level analytics</div>", unsafe_allow_html=True)
    st.subheader("Alarm and Verification Timeline")

    if filtered_sessions.empty:
        st.info("No sessions match the current filters.")
    else:
        session_options = filtered_sessions["session_id"].dropna().astype(str).unique().tolist()
        selected_session = st.selectbox("Inspect an individual session", session_options)

        selected_row = filtered_sessions[
            filtered_sessions["session_id"].astype(str) == selected_session
        ].iloc[0]

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Session outcome", str(selected_row["final_status"]))
        c2.metric("Alarm response", fmt_seconds(selected_row["alarm_response_sec"]))
        c3.metric("Scheduled → alarm off", fmt_seconds(selected_row["scheduled_to_alarm_off_sec"]))
        c4.metric("Verification duration", fmt_seconds(selected_row["verification_duration_sec"]))

        timeline_fields = [
            ("Alarm set", "alarm_set_time"),
            ("Alarm ringing", "alarm_ring_start_time"),
            ("Alarm off", "alarm_off_time"),
            ("Stage 1 start", "stage1_start_time"),
            ("Stage 1 end", "stage1_end_time"),
            ("Stage 2 start", "stage2_start_time"),
            ("Stage 2 end", "stage2_end_time"),
            ("Stage 3 start", "stage3_start_time"),
            ("Stage 3 end", "stage3_end_time"),
        ]

        timeline_df = pd.DataFrame(
            {
                "Event": [label for label, _ in timeline_fields],
                "Timestamp": [selected_row[col] for _, col in timeline_fields],
            }
        )
        timeline_df = timeline_df.dropna(subset=["Timestamp"])

        if not timeline_df.empty:
            fig = go.Figure()
            base_time = timeline_df["Timestamp"].min()
            timeline_df["Elapsed (min)"] = (
                timeline_df["Timestamp"] - base_time
            ).dt.total_seconds() / 60

            fig.add_trace(
                go.Scatter(
                    x=timeline_df["Elapsed (min)"],
                    y=timeline_df["Event"],
                    mode="markers+lines",
                    marker=dict(size=11, color="#42c8f5"),
                    line=dict(color="#42c8f5", width=2),
                    text=timeline_df["Timestamp"].dt.strftime("%Y-%m-%d %H:%M:%S"),
                    hovertemplate="%{y}<br>Elapsed: %{x:.1f} min<br>%{text}<extra></extra>",
                )
            )
            fig.update_layout(
                title="Elapsed timeline for selected session",
                xaxis_title="Elapsed time (minutes)",
                yaxis_title="Event",
            )
            st.plotly_chart(style_fig(fig, 430), use_container_width=True)

        st.markdown("#### Selected Session Details")
        detail_cols = [
            "session_id", "final_status", "failure_stage", "failure_reason",
            "pattern_success_count", "pattern_failure_count",
            "stage1_pass_count", "stage1_fail_count",
            "stage2_pass_count", "stage2_fail_count",
            "stage3_pass_count", "stage3_fail_count",
        ]
        st.dataframe(
            selected_row[detail_cols].to_frame("Value"),
            use_container_width=True,
        )

        st.markdown("#### Verification Duration by Session")
        duration_plot = filtered_sessions[
            ["session_id", "stage1_duration_sec", "stage2_duration_sec", "stage3_duration_sec"]
        ].melt(
            id_vars="session_id",
            var_name="Stage",
            value_name="Duration (sec)",
        )
        duration_plot["Stage"] = duration_plot["Stage"].str.replace("_duration_sec", "", regex=False).str.upper()
        fig = px.bar(
            duration_plot,
            x="session_id",
            y="Duration (sec)",
            color="Stage",
            barmode="group",
            title="",
        )
        st.plotly_chart(style_fig(fig, 420), use_container_width=True)


# ============================================================
# TAB 3 — RADAR ANALYSIS
# ============================================================

with tab_radar:
    st.markdown("<div class='wv-section'>Radar activity analytics</div>", unsafe_allow_html=True)
    st.subheader("Radar Evaluation Windows")

    if filtered_radar.empty:
        st.info("No radar windows match the current session/stage filters.")
    else:
        total_windows = len(filtered_radar)
        total_valid_samples = filtered_radar["valid_sample_count"].sum()
        total_movement_samples = filtered_radar["movement_sample_count"].sum()
        total_stationary_samples = filtered_radar["stationary_sample_count"].sum()
        total_radar_errors = filtered_radar["sensor_error_count"].sum()

        kpi_row(
            [
                ("Radar Windows", f"{total_windows:,}", None),
                ("Valid Samples", f"{int(total_valid_samples):,}" if pd.notna(total_valid_samples) else "—", None),
                ("Movement Samples", f"{int(total_movement_samples):,}" if pd.notna(total_movement_samples) else "—", None),
                ("Stationary Samples", f"{int(total_stationary_samples):,}" if pd.notna(total_stationary_samples) else "—", None),
                ("Sensor Errors", f"{int(total_radar_errors):,}" if pd.notna(total_radar_errors) else "—", None),
            ]
        )

        radar_left, radar_right = st.columns(2)

        with radar_left:
            st.markdown("#### Movement vs Stationary Samples")
            activity_df = pd.DataFrame(
                {
                    "Activity": ["Movement", "Stationary"],
                    "Samples": [total_movement_samples, total_stationary_samples],
                }
            )
            fig = px.bar(
                activity_df,
                x="Activity",
                y="Samples",
                color="Activity",
                title="",
                text_auto=True,
            )
            st.plotly_chart(style_fig(fig, 350), use_container_width=True)

        with radar_right:
            st.markdown("#### Radar Window Outcomes")
            outcome_df = filtered_radar["window_result"].fillna("UNKNOWN").value_counts().reset_index()
            outcome_df.columns = ["Result", "Windows"]
            fig = px.pie(outcome_df, names="Result", values="Windows", hole=0.5, title="")
            st.plotly_chart(style_fig(fig, 350), use_container_width=True)

        st.markdown("#### Activity Across Evaluation Windows")
        timeline_radar = filtered_radar.sort_values("window_start_time").copy()
        timeline_radar["window_label"] = (
            timeline_radar["session_id"].astype(str)
            + " | S"
            + timeline_radar["stage_number"].astype("Int64").astype(str)
            + " | W"
            + timeline_radar["window_index"].astype("Int64").astype(str)
        )
        fig = go.Figure()
        fig.add_trace(
            go.Bar(
                x=timeline_radar["window_label"],
                y=timeline_radar["movement_sample_count"],
                name="Movement samples",
                marker_color="#42c8f5",
            )
        )
        fig.add_trace(
            go.Bar(
                x=timeline_radar["window_label"],
                y=timeline_radar["stationary_sample_count"],
                name="Stationary samples",
                marker_color="#21c58e",
            )
        )
        fig.update_layout(barmode="group", xaxis_title="Session / Stage / Window", yaxis_title="Sample count")
        st.plotly_chart(style_fig(fig, 430), use_container_width=True)

        st.markdown("#### Radar Energy Statistics")
        energy_cols = [
            "moving_energy_avg", "stationary_energy_avg",
            "moving_energy_max", "stationary_energy_max"
        ]
        energy_df = filtered_radar[["stage_number"] + energy_cols].melt(
            id_vars="stage_number",
            var_name="Metric",
            value_name="Energy",
        )
        energy_df["Stage"] = energy_df["stage_number"].map({2: "Stage 2", 3: "Stage 3"})
        fig = px.box(
            energy_df,
            x="Stage",
            y="Energy",
            color="Metric",
            title="",
        )
        st.plotly_chart(style_fig(fig, 400), use_container_width=True)

        st.markdown("#### Radar Window Records")
        radar_display_cols = [
            "session_id", "stage_number", "window_index",
            "window_start_time", "window_end_time",
            "window_duration_sec_derived", "valid_sample_count",
            "movement_sample_count", "stationary_sample_count",
            "movement_pct", "stationary_pct",
            "window_result", "sensor_error_count",
        ]
        st.dataframe(
            filtered_radar[radar_display_cols].rename(
                columns={
                    "session_id": "Session",
                    "stage_number": "Stage",
                    "window_index": "Window",
                    "window_start_time": "Start",
                    "window_end_time": "End",
                    "window_duration_sec_derived": "Duration (s)",
                    "valid_sample_count": "Valid samples",
                    "movement_sample_count": "Movement samples",
                    "stationary_sample_count": "Stationary samples",
                    "movement_pct": "Movement (%)",
                    "stationary_pct": "Stationary (%)",
                    "window_result": "Result",
                    "sensor_error_count": "Sensor errors",
                }
            ),
            use_container_width=True,
            hide_index=True,
        )


# ============================================================
# TAB 4 — STAGE ANALYSIS
# ============================================================

with tab_stages:
    st.markdown("<div class='wv-section'>Verification stage performance</div>", unsafe_allow_html=True)
    st.subheader("Stage 1 • Stage 2 • Stage 3")

    if filtered_sessions.empty:
        st.info("No sessions match the current filters.")
    else:
        stage_metrics = []
        for stage in [1, 2, 3]:
            pass_count = filtered_sessions[f"stage{stage}_pass_count"].fillna(0).sum()
            fail_count = filtered_sessions[f"stage{stage}_fail_count"].fillna(0).sum()
            total_count = pass_count + fail_count
            success_rate = pass_count / total_count * 100 if total_count > 0 else np.nan
            avg_duration = filtered_sessions[f"stage{stage}_duration_sec"].mean()
            stage_metrics.append(
                {
                    "Stage": f"Stage {stage}",
                    "Pass count": pass_count,
                    "Fail count": fail_count,
                    "Success rate (%)": success_rate,
                    "Average duration (sec)": avg_duration,
                }
            )

        stage_df = pd.DataFrame(stage_metrics)

        c1, c2, c3 = st.columns(3)
        for col, row in zip([c1, c2, c3], stage_metrics):
            col.metric(
                f"{row['Stage']} success rate",
                f"{row['Success rate (%)']:.1f}%" if pd.notna(row["Success rate (%)"]) else "—",
            )
            col.caption(
                f"Pass: {int(row['Pass count'])} · Fail: {int(row['Fail count'])} · Avg duration: {fmt_seconds(row['Average duration (sec)'])}"
            )

        left, right = st.columns(2)
        with left:
            st.markdown("#### Stage Success Rate")
            fig = px.bar(
                stage_df,
                x="Stage",
                y="Success rate (%)",
                color="Stage",
                title="",
                text_auto=".1f",
            )
            fig.update_yaxes(range=[0, 100])
            st.plotly_chart(style_fig(fig, 360), use_container_width=True)

        with right:
            st.markdown("#### Stage Average Duration")
            fig = px.bar(
                stage_df,
                x="Stage",
                y="Average duration (sec)",
                color="Stage",
                title="",
                text_auto=".0f",
            )
            st.plotly_chart(style_fig(fig, 360), use_container_width=True)

        st.markdown("#### Pass / Fail Counts")
        pass_fail_df = stage_df.melt(
            id_vars="Stage",
            value_vars=["Pass count", "Fail count"],
            var_name="Outcome",
            value_name="Count",
        )
        fig = px.bar(
            pass_fail_df,
            x="Stage",
            y="Count",
            color="Outcome",
            barmode="group",
            title="",
            color_discrete_map={"Pass count": "#21c58e", "Fail count": "#ef5350"},
        )
        st.plotly_chart(style_fig(fig, 380), use_container_width=True)

        st.markdown("#### Failure Stage Distribution")
        failures = filtered_sessions[
            filtered_sessions["final_status"].isin(["FAILURE", "TIMEOUT"])
        ].copy()
        if not failures.empty:
            failure_stage_df = (
                failures["failure_stage"].fillna("NOT SPECIFIED").replace("", "NOT SPECIFIED")
                .value_counts()
                .rename_axis("Failure stage")
                .reset_index(name="Sessions")
            )
            fig = px.bar(
                failure_stage_df,
                x="Failure stage",
                y="Sessions",
                color="Failure stage",
                title="",
            )
            st.plotly_chart(style_fig(fig, 350), use_container_width=True)
        else:
            st.info("No FAILURE or TIMEOUT sessions in the selected data.")

        st.markdown("#### Radar Stage Comparison")
        if not filtered_radar_summary.empty:
            stage_radar_plot = filtered_radar_summary.copy()
            stage_radar_plot["Stage"] = stage_radar_plot["stage_number"].map(
                {2: "Stage 2", 3: "Stage 3"}
            )
            fig = px.bar(
                stage_radar_plot,
                x="Stage",
                y="radar_movement_pct",
                color="session_id",
                title="Movement sample percentage by session and stage",
                labels={"radar_movement_pct": "Movement (%)"},
            )
            st.plotly_chart(style_fig(fig, 400), use_container_width=True)
        else:
            st.info("No radar stage summary available.")


# ============================================================
# TAB 5 — DATA & QUALITY
# ============================================================

with tab_quality:
    st.markdown("<div class='wv-section'>Data inspection and validation</div>", unsafe_allow_html=True)
    st.subheader("Dataset Quality")

    quality_messages = st.session_state.quality_messages
    show_validation_messages(quality_messages)

    quality_stats = st.session_state.quality_stats
    if quality_stats:
        quality_cols = st.columns(4)
        stats_to_show = [
            ("Session rows", quality_stats.get("session_rows_uploaded", 0)),
            ("Radar rows", quality_stats.get("radar_rows_uploaded", 0)),
            ("Unmatched radar rows", quality_stats.get("unmatched_radar_rows", 0)),
            ("Duplicate session rows", quality_stats.get("duplicate_session_id_rows", 0)),
        ]
        for col, (label, value) in zip(quality_cols, stats_to_show):
            col.metric(label, f"{value:,}")

        with st.expander("Full validation counters", expanded=False):
            quality_table = pd.DataFrame(
                [{"Check": k.replace("_", " ").title(), "Count": v} for k, v in quality_stats.items()]
            )
            st.dataframe(quality_table, use_container_width=True, hide_index=True)

    st.markdown("#### Dataset Preview")
    preview_choice = st.radio(
        "Select dataset",
        ["Session records", "Radar window records"],
        horizontal=True,
    )

    if preview_choice == "Session records":
        st.caption("Feature-enriched session records")
        st.dataframe(sessions, use_container_width=True, hide_index=True)
        st.download_button(
            "⬇ Download analyzed sessions CSV",
            data=to_csv_bytes(sessions),
            file_name=make_download_name("wakeverify_sessions_analyzed"),
            mime="text/csv",
        )
    else:
        st.caption("Feature-enriched radar window records")
        st.dataframe(radar, use_container_width=True, hide_index=True)
        st.download_button(
            "⬇ Download analyzed radar CSV",
            data=to_csv_bytes(radar),
            file_name=make_download_name("wakeverify_radar_analyzed"),
            mime="text/csv",
        )

    st.markdown("#### Download Analysis Summary")
    summary = {
        "source_mode": st.session_state.source_mode,
        "analysis_timestamp": datetime.now().isoformat(timespec="seconds"),
        "sessions_analyzed": int(len(sessions)),
        "radar_windows_analyzed": int(len(radar)),
        "successful_sessions": int((sessions["final_status"] == "SUCCESS").sum()),
        "failed_sessions": int((sessions["final_status"] == "FAILURE").sum()),
        "timeout_sessions": int((sessions["final_status"] == "TIMEOUT").sum()),
        "aborted_sessions": int((sessions["final_status"] == "ABORTED").sum()),
        "radar_sensor_errors": int(
            radar["sensor_error_count"].fillna(0).sum()
        ) if not radar.empty else 0,
    }
    summary_df = pd.DataFrame([summary])
    st.dataframe(summary_df, use_container_width=True, hide_index=True)
    st.download_button(
        "⬇ Download analysis summary CSV",
        data=to_csv_bytes(summary_df),
        file_name=make_download_name("wakeverify_analysis_summary"),
        mime="text/csv",
    )

    st.markdown("#### Original Dataset Downloads")
    c1, c2 = st.columns(2)
    with c1:
        st.download_button(
            "⬇ Download original sessions data",
            data=to_csv_bytes(raw_sessions),
            file_name=make_download_name("sessions_original"),
            mime="text/csv",
        )
    with c2:
        st.download_button(
            "⬇ Download original radar data",
            data=to_csv_bytes(raw_radar),
            file_name=make_download_name("radar_windows_original"),
            mime="text/csv",
        )


# ============================================================
# FOOTER
# ============================================================

st.divider()
st.markdown(
    """
    <div style="text-align:center;color:#8195ad;font-size:0.8rem;">
    WakeVerify • Smart Alarm Analytics • Simulation and CSV analysis<br>
    Dashboard analytics describe recorded system behavior; they do not independently establish physiological wakefulness.
    </div>
    """,
    unsafe_allow_html=True,
)
