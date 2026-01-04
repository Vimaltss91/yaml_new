"""
Validation Report Module

Provides the ValidationReport class for tracking and reporting validation results.
"""
import logging
from typing import List, Dict, Tuple

# Will be initialized when used
logger = None

def get_logger():
    """Get the logger instance."""
    global logger
    if logger is None:
        logger = logging.getLogger('yaml_merger')
    return logger


class ValidationReport:
    """Track validation results and generate comprehensive reports.
    
    Attributes:
        passed: List of (path, message) tuples for passing checks
        failed: List of (path, message) tuples for failing checks
        warnings: List of (path, message) tuples for warnings
        service_counts: Dict tracking counts per service
    """
    
    def __init__(self) -> None:
        """Initialize validation report with empty result lists."""
        self.passed: List[Tuple[str, str]] = []
        self.failed: List[Tuple[str, str]] = []
        self.warnings: List[Tuple[str, str]] = []
        self.service_counts: Dict[str, Dict[str, int]] = {}
    
    def add_pass(self, path: str, message: str) -> None:
        """Record a passing validation check."""
        self.passed.append((path, message))
        self._update_counts(path, 'passed')
    
    def add_fail(self, path: str, message: str) -> None:
        """Record a failing validation check."""
        self.failed.append((path, message))
        self._update_counts(path, 'failed')
    
    def add_warning(self, path: str, message: str) -> None:
        """Record a validation warning."""
        self.warnings.append((path, message))
        self._update_counts(path, 'warnings')
        
    def _update_counts(self, path: str, status: str) -> None:
        """Update service counts helper."""
        service = path.split('.')[0]
        if service not in self.service_counts:
            self.service_counts[service] = {
                'passed': 0, 'failed': 0, 'warnings': 0
            }
        self.service_counts[service][status] += 1
    
    def print_report(self) -> bool:
        """Print the validation report and return success status."""
        global logger
        if logger is None:
            logger = get_logger()
            
        if self.passed:
            logger.info(f"\n[PASSED] {len(self.passed)} checks passed:")
            for path, msg in self.passed:
                logger.debug(f"  [OK] {path} - {msg}")
        
        if self.warnings:
            logger.warning(f"\n[WARNINGS] {len(self.warnings)} warnings:")
            for path, msg in self.warnings:
                logger.warning(f"  [!] {path}")
                logger.warning(f"      {msg}")
        
        if self.failed:
            logger.error(f"\n[FAILED] {len(self.failed)} checks failed:")
            for path, msg in self.failed:
                logger.error(f"  [X] {path}")
                logger.error(f"      {msg}")
        
        logger.info("\n" + "=" * 80)
        logger.info(" PER-SERVICE VALIDATION COUNTS ".center(80, "="))
        logger.info("=" * 80)
        
        # Print per-service counts
        for service in sorted(self.service_counts.keys()):
            counts = self.service_counts[service]
            total = counts['passed'] + counts['failed'] + counts['warnings']
            
            # Construct log message
            msg_parts = [f"{service}: {total} checks ({counts['passed']} passed"]
            if counts['warnings'] > 0:
                msg_parts.append(f", {counts['warnings']} warnings")
            if counts['failed'] > 0:
                msg_parts.append(f", {counts['failed']} FAILED")
            msg_parts.append(")")
            
            full_msg = "".join(msg_parts)
            
            if counts['failed'] > 0:
                logger.error(f"[X] {full_msg}")
            elif counts['warnings'] > 0:
                logger.warning(f"[!] {full_msg}")
            else:
                logger.info(f"[OK] {full_msg}")
        
        summary = f" OVERALL SUMMARY: {len(self.passed)} passed, {len(self.warnings)} warnings, {len(self.failed)} failed "
        logger.info("\n" + "=" * 80)
        logger.info(summary.center(80))
        logger.info("=" * 80)
        
        return len(self.failed) == 0
