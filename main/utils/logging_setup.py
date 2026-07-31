#!/usr/bin/env python3
import structlog, logging, sys
from pathlib import Path

def setup_logging(component_name: str, log_dir: str = "./logs"):
    log_path = Path(log_dir); log_path.mkdir(parents=True, exist_ok=True)
    structlog.configure(
        processors=[structlog.stdlib.filter_by_level, structlog.stdlib.add_logger_name, structlog.stdlib.add_log_level,
                    structlog.stdlib.PositionalArgumentsFormatter(), structlog.processors.TimeStamper(fmt="iso"),
                    structlog.processors.StackInfoRenderer(), structlog.processors.format_exc_info,
                    structlog.processors.UnicodeDecoder(), structlog.processors.JSONRenderer()],
        context_class=dict, logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger, cache_logger_on_first_use=True)
    logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
                        handlers=[logging.FileHandler(log_path / f"{component_name}.log"), logging.StreamHandler(sys.stdout)])
    return structlog.get_logger(component_name)