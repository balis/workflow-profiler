"""Verification and plausibility checking for Workflow Profiler agent."""

from dataclasses import dataclass, field
from typing import Optional

from .models import (
    Evidence, Claim, TaskProfile, VerificationStatus,
    ResourceCategory
)
from .config import (
    MAX_CPU_UTILIZATION, MIN_CPU_UTILIZATION,
    MAX_MEMORY_MB, MIN_MEMORY_MB,
    CPU_BOUND_THRESHOLD, IO_BOUND_THRESHOLD,
    SOURCE_RELIABILITY, MIN_CONFIDENCE_THRESHOLD
)


@dataclass
class PlausibilityResult:
    """Result of a plausibility check."""
    is_plausible: bool
    issues: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    confidence_adjustment: float = 0.0
    suggested_fixes: dict = field(default_factory=dict)


class PlausibilityChecker:
    """
    Performs domain-specific sanity checks on claims and estimates.
    Catches hallucinations and inconsistencies.
    """

    def __init__(self):
        # Domain-specific memory expectations (in MB)
        self.memory_expectations = {
            "genomics": {"min": 500, "typical": 8000, "max": 64000},
            "astronomy": {"min": 128, "typical": 1000, "max": 16000},
            "general": {"min": 64, "typical": 1000, "max": 32000},
        }

        # Category-specific CPU expectations
        self.cpu_expectations = {
            ResourceCategory.CPU_BOUND: {"min": 0.5, "typical": 0.8, "max": 1.0},
            ResourceCategory.IO_BOUND: {"min": 0.05, "typical": 0.2, "max": 0.5},
            ResourceCategory.MEMORY_BOUND: {"min": 0.3, "typical": 0.5, "max": 0.8},
            ResourceCategory.BALANCED: {"min": 0.3, "typical": 0.5, "max": 0.8},
            ResourceCategory.UNKNOWN: {"min": 0.1, "typical": 0.5, "max": 1.0},
        }

    def check_profile(self, profile: TaskProfile, domain: str = "general") -> PlausibilityResult:
        """
        Check if a task profile is plausible.

        Args:
            profile: The TaskProfile to check
            domain: The domain context (genomics, astronomy, general)

        Returns:
            PlausibilityResult with findings
        """
        result = PlausibilityResult(is_plausible=True)

        # Check CPU utilization
        if profile.cpu_util is not None:
            cpu_result = self._check_cpu_utilization(
                profile.cpu_util, profile.category
            )
            if not cpu_result.is_plausible:
                result.is_plausible = False
            result.issues.extend(cpu_result.issues)
            result.warnings.extend(cpu_result.warnings)
            result.confidence_adjustment += cpu_result.confidence_adjustment
            result.suggested_fixes.update(cpu_result.suggested_fixes)

        # Check memory
        if profile.memory_mb is not None:
            mem_result = self._check_memory(profile.memory_mb, domain)
            if not mem_result.is_plausible:
                result.is_plausible = False
            result.issues.extend(mem_result.issues)
            result.warnings.extend(mem_result.warnings)
            result.confidence_adjustment += mem_result.confidence_adjustment
            result.suggested_fixes.update(mem_result.suggested_fixes)

        # Check category consistency
        cat_result = self._check_category_consistency(profile)
        result.warnings.extend(cat_result.warnings)
        result.confidence_adjustment += cat_result.confidence_adjustment

        return result

    def _check_cpu_utilization(
        self, cpu_util: float, category: ResourceCategory
    ) -> PlausibilityResult:
        """Check CPU utilization value for plausibility."""
        result = PlausibilityResult(is_plausible=True)

        # Hard bounds
        if cpu_util < MIN_CPU_UTILIZATION:
            result.is_plausible = False
            result.issues.append(
                f"CPU utilization {cpu_util} is below minimum {MIN_CPU_UTILIZATION}"
            )
            result.suggested_fixes["cpu_util"] = MIN_CPU_UTILIZATION
            result.confidence_adjustment -= 0.3

        elif cpu_util > MAX_CPU_UTILIZATION:
            result.is_plausible = False
            result.issues.append(
                f"CPU utilization {cpu_util} exceeds maximum {MAX_CPU_UTILIZATION}"
            )
            result.suggested_fixes["cpu_util"] = MAX_CPU_UTILIZATION
            result.confidence_adjustment -= 0.3

        # Category-specific expectations
        expectations = self.cpu_expectations.get(
            category, self.cpu_expectations[ResourceCategory.UNKNOWN]
        )

        if cpu_util < expectations["min"]:
            result.warnings.append(
                f"CPU utilization {cpu_util:.0%} is low for {category.value} task "
                f"(expected at least {expectations['min']:.0%})"
            )
            result.confidence_adjustment -= 0.1

        elif cpu_util > expectations["max"]:
            result.warnings.append(
                f"CPU utilization {cpu_util:.0%} is high for {category.value} task "
                f"(expected at most {expectations['max']:.0%})"
            )
            result.confidence_adjustment -= 0.1

        return result

    def _check_memory(self, memory_mb: float, domain: str) -> PlausibilityResult:
        """Check memory value for plausibility."""
        result = PlausibilityResult(is_plausible=True)

        # Hard bounds
        if memory_mb < MIN_MEMORY_MB:
            result.is_plausible = False
            result.issues.append(
                f"Memory {memory_mb} MB is below minimum {MIN_MEMORY_MB} MB"
            )
            result.suggested_fixes["memory_mb"] = MIN_MEMORY_MB
            result.confidence_adjustment -= 0.3

        elif memory_mb > MAX_MEMORY_MB:
            result.is_plausible = False
            result.issues.append(
                f"Memory {memory_mb} MB exceeds maximum {MAX_MEMORY_MB} MB"
            )
            result.suggested_fixes["memory_mb"] = MAX_MEMORY_MB
            result.confidence_adjustment -= 0.3

        # Domain-specific expectations
        expectations = self.memory_expectations.get(
            domain, self.memory_expectations["general"]
        )

        if memory_mb < expectations["min"]:
            result.warnings.append(
                f"Memory {memory_mb} MB is low for {domain} domain "
                f"(expected at least {expectations['min']} MB)"
            )
            result.confidence_adjustment -= 0.05

        elif memory_mb > expectations["max"]:
            result.warnings.append(
                f"Memory {memory_mb} MB is high for {domain} domain "
                f"(expected at most {expectations['max']} MB)"
            )
            result.confidence_adjustment -= 0.1

        return result

    def _check_category_consistency(self, profile: TaskProfile) -> PlausibilityResult:
        """Check if CPU/memory/IO values are consistent with category."""
        result = PlausibilityResult(is_plausible=True)

        if profile.cpu_util is None:
            return result

        category = profile.category

        # CPU-bound should have high CPU utilization
        if category == ResourceCategory.CPU_BOUND:
            if profile.cpu_util < CPU_BOUND_THRESHOLD:
                result.warnings.append(
                    f"Task categorized as CPU_bound but CPU utilization is only "
                    f"{profile.cpu_util:.0%} (expected >= {CPU_BOUND_THRESHOLD:.0%})"
                )
                result.confidence_adjustment -= 0.1

        # IO-bound should have lower CPU utilization
        elif category == ResourceCategory.IO_BOUND:
            if profile.cpu_util > IO_BOUND_THRESHOLD:
                result.warnings.append(
                    f"Task categorized as IO_bound but CPU utilization is "
                    f"{profile.cpu_util:.0%} (expected <= {IO_BOUND_THRESHOLD:.0%})"
                )
                result.confidence_adjustment -= 0.1

        return result

    def check_claim(self, claim: Claim) -> PlausibilityResult:
        """
        Check if a claim is well-supported and plausible.

        Args:
            claim: The Claim to verify

        Returns:
            PlausibilityResult with findings
        """
        result = PlausibilityResult(is_plausible=True)

        # Check evidence quality
        if not claim.evidence:
            result.warnings.append("Claim has no supporting evidence")
            result.confidence_adjustment -= 0.3

        else:
            # Check source reliability
            total_reliability = 0.0
            for ev in claim.evidence:
                source_weight = SOURCE_RELIABILITY.get(ev.source_type, 0.3)
                total_reliability += source_weight * ev.reliability

            avg_reliability = total_reliability / len(claim.evidence)

            if avg_reliability < 0.5:
                result.warnings.append(
                    f"Evidence reliability is low ({avg_reliability:.0%})"
                )
                result.confidence_adjustment -= 0.2

        # Check for contradictions
        if claim.contradictions:
            result.warnings.append(
                f"Claim has {len(claim.contradictions)} contradicting evidence(s)"
            )
            result.confidence_adjustment -= 0.15 * len(claim.contradictions)

        # Check confidence level
        if claim.confidence < MIN_CONFIDENCE_THRESHOLD:
            result.warnings.append(
                f"Claim confidence {claim.confidence:.0%} is below threshold "
                f"{MIN_CONFIDENCE_THRESHOLD:.0%}"
            )

        return result

    def verify_evidence(self, evidence: Evidence) -> PlausibilityResult:
        """
        Verify a piece of evidence for quality and reliability.

        Args:
            evidence: The Evidence to verify

        Returns:
            PlausibilityResult with findings
        """
        result = PlausibilityResult(is_plausible=True)

        # Check source type reliability
        source_reliability = SOURCE_RELIABILITY.get(evidence.source_type, 0.3)

        if source_reliability < 0.5:
            result.warnings.append(
                f"Source type '{evidence.source_type}' has low reliability "
                f"({source_reliability:.0%})"
            )

        # Check extraction method
        if evidence.extraction_method == "inference":
            result.warnings.append(
                "Evidence was inferred rather than directly quoted"
            )
            result.confidence_adjustment -= 0.1

        # Check if evidence has context
        if not evidence.raw_context and evidence.extraction_method == "direct_quote":
            result.warnings.append(
                "Direct quote lacks surrounding context for verification"
            )
            result.confidence_adjustment -= 0.05

        return result

    def compute_adjusted_confidence(
        self, base_confidence: float, plausibility_result: PlausibilityResult
    ) -> float:
        """
        Compute adjusted confidence based on plausibility check results.

        Args:
            base_confidence: Original confidence score
            plausibility_result: Results from plausibility check

        Returns:
            Adjusted confidence score (0.0-1.0)
        """
        adjusted = base_confidence + plausibility_result.confidence_adjustment

        # Clamp to valid range
        return max(0.0, min(1.0, adjusted))


def verify_task_profile(profile: TaskProfile, domain: str = "general") -> TaskProfile:
    """
    Verify and potentially adjust a task profile.

    Args:
        profile: The TaskProfile to verify
        domain: Domain context

    Returns:
        Verified/adjusted TaskProfile
    """
    checker = PlausibilityChecker()
    result = checker.check_profile(profile, domain)

    # Apply suggested fixes for implausible values
    if not result.is_plausible:
        if "cpu_util" in result.suggested_fixes:
            profile.cpu_util = result.suggested_fixes["cpu_util"]
            profile.warnings.append(
                f"CPU utilization adjusted to {profile.cpu_util}"
            )

        if "memory_mb" in result.suggested_fixes:
            profile.memory_mb = result.suggested_fixes["memory_mb"]
            profile.warnings.append(
                f"Memory adjusted to {profile.memory_mb} MB"
            )

    # Add warnings
    profile.warnings.extend(result.warnings)

    # Adjust confidence
    profile.overall_confidence = checker.compute_adjusted_confidence(
        profile.overall_confidence, result
    )

    return profile
