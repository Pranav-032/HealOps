"""
Scrapers sub-package for extracting live container logs and telemetry traces.
"""

try:
    from backend.module_1_telemetry.scrapers.log_parser import LogParser
except ImportError:
    from module_1_telemetry.scrapers.log_parser import LogParser

__all__ = ["LogParser"]