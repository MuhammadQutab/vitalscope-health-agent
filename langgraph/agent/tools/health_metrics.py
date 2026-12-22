"""Tool 6 (custom, domain-specific): Health Metrics - same inputs/outputs as the n8n tool.

BMI + category, BMR (Mifflin-St Jeor), maintenance calories, and a daily water target.
General estimates only, not medical advice.
"""

import json
from typing import Literal

from langchain_core.tools import tool

ACTIVITY_FACTORS = {
    "sedentary": 1.2,
    "light": 1.375,
    "moderate": 1.55,
    "active": 1.725,
    "very_active": 1.9,
}


def bmi_category(bmi: float) -> str:
    if bmi < 18.5:
        return "Underweight"
    if bmi < 25:
        return "Healthy weight"
    if bmi < 30:
        return "Overweight"
    return "Obese"


def compute_metrics(
    weight_kg: float, height_cm: float, age: int, sex: str, activity_level: str = "moderate"
) -> dict:
    if not (20 <= weight_kg <= 400):
        raise ValueError("weight_kg must be between 20 and 400")
    if not (80 <= height_cm <= 250):
        raise ValueError("height_cm must be between 80 and 250")
    if not (10 <= age <= 120):
        raise ValueError("age must be between 10 and 120")
    sex = (sex or "").lower()
    if sex not in ("male", "female"):
        raise ValueError("sex must be 'male' or 'female'")

    level = (activity_level or "moderate").lower()
    used = level if level in ACTIVITY_FACTORS else "moderate"  # n8n falls back to moderate

    bmi = weight_kg / (height_cm / 100) ** 2
    bmr = 10 * weight_kg + 6.25 * height_cm - 5 * age + (-161 if sex == "female" else 5)
    tdee = bmr * ACTIVITY_FACTORS[used]

    return {
        "bmi": round(bmi, 1),
        "bmiCategory": bmi_category(bmi),
        "bmrKcal": round(bmr),
        "maintenanceCaloriesKcal": round(tdee),
        "activityLevelUsed": used,
        "waterLitresPerDay": round(weight_kg * 0.035, 1),
        "note": "General estimates (Mifflin-St Jeor), not medical advice.",
    }


@tool
def health_metrics(
    weight_kg: float,
    height_cm: float,
    age: int,
    sex: Literal["male", "female"],
    activity_level: Literal["sedentary", "light", "moderate", "active", "very_active"] = "moderate",
) -> str:
    """Custom health and fitness tool. Given weight_kg, height_cm, age, sex (male or female)
    and activity_level (sedentary, light, moderate, active or very_active) it returns BMI,
    BMI category, BMR, maintenance calories per day and a daily water target. Use it for
    body-metric, calorie or hydration questions. Ask the user for any missing value.
    """
    try:
        return json.dumps(compute_metrics(weight_kg, height_cm, age, sex, activity_level))
    except ValueError as exc:
        return f"Health metrics error: {exc}"
