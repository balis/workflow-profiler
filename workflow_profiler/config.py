"""Configuration for Workflow Profiler agent."""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# API Keys
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
TAVILY_API_KEY = os.getenv("TAVILY_API_KEY")

# Model configuration
DEFAULT_MODEL = "gemini-2.0-flash"

# Paths
BASE_DIR = Path(__file__).parent.parent  # Project root
KNOWLEDGE_BASE_PATH = BASE_DIR / "data" / "knowledge_base.yaml"

# Agent configuration
MAX_RESEARCH_ITERATIONS = 3
MIN_CONFIDENCE_THRESHOLD = 0.5
HIGH_CONFIDENCE_THRESHOLD = 0.7

# Source reliability weights
SOURCE_RELIABILITY = {
    "peer_reviewed": 0.95,
    "official_docs": 0.85,
    "knowledge_base": 0.80,
    "web_authoritative": 0.70,
    "web_general": 0.50,
    "inferred": 0.40,
}

# Default resource values for unknown tasks
DEFAULT_CPU_REQUEST = "500m"
DEFAULT_CPU_LIMIT = "2000m"
DEFAULT_MEMORY_REQUEST = "1Gi"
DEFAULT_MEMORY_LIMIT = "4Gi"

# Plausibility check thresholds
MAX_CPU_UTILIZATION = 1.0
MIN_CPU_UTILIZATION = 0.0
MAX_MEMORY_MB = 1_000_000  # 1 TB
MIN_MEMORY_MB = 1
CPU_BOUND_THRESHOLD = 0.5
IO_BOUND_THRESHOLD = 0.5
