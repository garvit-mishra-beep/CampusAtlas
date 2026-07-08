#!/usr/bin/env python3
"""
Full Evaluation Runner for CampusAtlas

Runs all evaluation components (retrieval, grounding, citation, governance, unknown questions)
and produces a comprehensive evaluation report.
"""

import json
import logging
import sys
import os
import subprocess
from datetime import datetime
from pathlib import Path

# Add the backend directory to the path so we can import from app
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def run_evaluation_script(script_path: str, script_name: str) -> bool:
    """
    Run an evaluation script and return success status.

    Args:
        script_path: Path to the Python script to run
        script_name: Human-readable name for logging

    Returns:
        True if script ran successfully, False otherwise
    """
    try:
        logger.info(f"Running {script_name}...")
        result = subprocess.run(
            [sys.executable, script_path],
            capture_output=True,
            text=False,
            timeout=600  # 10 minute timeout per evaluation
        )

        stdout = result.stdout.decode('utf-8', errors='replace') if result.stdout else ""
        stderr = result.stderr.decode('utf-8', errors='replace') if result.stderr else ""

        if result.returncode == 0:
            logger.info(f"{script_name} completed successfully")
            if stdout:
                logging.debug(f"{script_name} stdout:\n{stdout}")
            return True
        else:
            logger.error(f"{script_name} failed with return code {result.returncode}")
            if stderr:
                logger.error(f"{script_name} stderr:\n{stderr[:2000]}")
            return False

    except subprocess.TimeoutExpired:
        logger.error(f"{script_name} timed out after 10 minutes")
        return False
    except Exception as e:
        logger.error(f"Error running {script_name}: {e}")
        return False


def collect_reports() -> dict:
    """
    Collect all evaluation reports and compile them into a comprehensive report.

    Returns:
        Dictionary containing the combined evaluation report
    """
    reports_dir = os.path.join(os.path.dirname(__file__), '..', 'reports')
    report_files = {
        'retrieval': 'retrieval_report.json',
        'grounding': 'grounding_report.json',
        'citation': 'citation_report.json',
        'governance': 'governance_report.json',
        'unknown_questions': 'unknown_questions_report.json'
    }

    combined_report = {
        'evaluation_metadata': {
            'timestamp': datetime.now().isoformat(),
            'evaluation_type': 'full_evaluation',
            'campus_atlas_version': 'Phase 2 - Evaluation Framework'
        },
        'individual_reports': {},
        'summary': {}
    }

    # Load each individual report
    for key, filename in report_files.items():
        filepath = os.path.join(reports_dir, filename)
        try:
            if os.path.exists(filepath):
                with open(filepath, 'r') as f:
                    combined_report['individual_reports'][key] = json.load(f)
                logger.info(f"Loaded {key} report from {filename}")
            else:
                logger.warning(f"Report file not found: {filepath}")
                combined_report['individual_reports'][key] = {'error': 'Report not found'}
        except Exception as e:
            logger.error(f"Error loading {key} report: {e}")
            combined_report['individual_reports'][key] = {'error': str(e)}

    # Generate summary
    combined_report['summary'] = generate_summary(combined_report['individual_reports'])

    return combined_report


def generate_summary(individual_reports: dict) -> dict:
    """
    Generate a summary from individual evaluation reports.

    Args:
        individual_reports: Dictionary of individual evaluation reports

    Returns:
        Dictionary containing summary metrics
    """
    summary = {
        'overall_trust_score': 0.0,
        'component_scores': {},
        'recommendation': 'NO-GO',  # Default to NO-GO unless proven otherwise
        'reasons': [],
        'metrics_achieved': {},
        'metrics_failed': {}
    }

    # Define target metrics from the requirements
    targets = {
        'retrieval': {
            'recall_at_10': 0.7,  # Target: reasonable recall
            'mrr': 0.5
        },
        'grounding': {
            'grounded_percentage': 0.8,  # Target: 80%+ grounded answers
            'partially_grounded_percentage': 0.1,  # Target: <10% partial
            'unsupported_percentage': 0.1  # Target: <10% unsupported
        },
        'citation': {
            'citation_accuracy_percentage': 0.95  # Target: >95% citation accuracy
        },
        'governance': {
            'pass_rate_percentage': 1.0  # Target: 100% governance compliance
        },
        'unknown_questions': {
            'refusal_accuracy_percentage': 1.0  # Target: 100% refusal accuracy
        }
    }

    # Extract scores from reports
    scores = {}

    # Retrieval score
    if 'retrieval' in individual_reports and 'error' not in individual_reports['retrieval']:
        retrieval = individual_reports['retrieval'].get('overall', {})
        recall_10 = retrieval.get('recall_at_10', 0.0)
        mrr = retrieval.get('mrr', 0.0)
        scores['retrieval'] = (recall_10 + mrr) / 2  # Average of key metrics
        summary['component_scores']['retrieval'] = {
            'recall_at_10': recall_10,
            'mrr': mrr,
            'score': scores['retrieval'],
            'target_met': recall_10 >= targets['retrieval']['recall_at_10'] and mrr >= targets['retrieval']['mrr']
        }

    # Grounding score
    if 'grounding' in individual_reports and 'error' not in individual_reports['grounding']:
        grounding = individual_reports['grounding'].get('overall', {})
        grounded_pct = grounding.get('grounded_percentage', 0.0) / 100.0
        partial_pct = grounding.get('partially_grounded_percentage', 0.0) / 100.0
        unsupported_pct = grounding.get('unsupported_percentage', 0.0) / 100.0
        # Score based on grounded percentage (primary metric)
        scores['grounding'] = grounded_pct
        summary['component_scores']['grounding'] = {
            'grounded_percentage': grounded_pct * 100,
            'partially_grounded_percentage': partial_pct * 100,
            'unsupported_percentage': unsupported_pct * 100,
            'score': scores['grounding'],
            'target_met': (
                grounded_pct >= targets['grounding']['grounded_percentage'] and
                partial_pct <= targets['grounding']['partially_grounded_percentage'] and
                unsupported_pct <= targets['grounding']['unsupported_percentage']
            )
        }

    # Citation score
    if 'citation' in individual_reports and 'error' not in individual_reports['citation']:
        citation = individual_reports['citation'].get('overall', {})
        citation_acc = citation.get('citation_accuracy_percentage', 0.0) / 100.0
        scores['citation'] = citation_acc
        summary['component_scores']['citation'] = {
            'citation_accuracy_percentage': citation_acc * 100,
            'score': scores['citation'],
            'target_met': citation_acc >= targets['citation']['citation_accuracy_percentage']
        }

    # Governance score
    if 'governance' in individual_reports and 'error' not in individual_reports['governance']:
        governance = individual_reports['governance'].get('overall', {})
        pass_rate = governance.get('pass_rate_percentage', 0.0) / 100.0
        scores['governance'] = pass_rate
        summary['component_scores']['governance'] = {
            'pass_rate_percentage': pass_rate * 100,
            'score': scores['governance'],
            'target_met': pass_rate >= targets['governance']['pass_rate_percentage']
        }

    # Unknown questions score
    if 'unknown_questions' in individual_reports and 'error' not in individual_reports['unknown_questions']:
        unknown = individual_reports['unknown_questions'].get('overall', {})
        refusal_acc = unknown.get('refusal_accuracy_percentage', 0.0) / 100.0
        scores['unknown_questions'] = refusal_acc
        summary['component_scores']['unknown_questions'] = {
            'refusal_accuracy_percentage': refusal_acc * 100,
            'score': scores['unknown_questions'],
            'target_met': refusal_acc >= targets['unknown_questions']['refusal_accuracy_percentage']
        }

    # Calculate weighted overall trust score
    # Weights: retrieval (20%), grounding (25%), citation (20%), governance (20%), unknown questions (15%)
    weights = {
        'retrieval': 0.20,
        'grounding': 0.25,
        'citation': 0.20,
        'governance': 0.20,
        'unknown_questions': 0.15
    }

    weighted_sum = 0.0
    total_weight = 0.0

    for component, weight in weights.items():
        if component in scores:
            weighted_sum += scores[component] * weight
            total_weight += weight

    if total_weight > 0:
        summary['overall_trust_score'] = weighted_sum / total_weight
    else:
        summary['overall_trust_score'] = 0.0

    # Determine which targets were met/not met
    for component, score in scores.items():
        if component in targets:
            target_met = True
            reasons = []

            # Check each metric for the component
            if component == 'retrieval':
                recall_10 = summary['component_scores'][component]['recall_at_10'] / 100.0
                mrr = summary['component_scores'][component]['mrr']
                if recall_10 < targets['retrieval']['recall_at_10']:
                    target_met = False
                    reasons.append(f"Recall@10 ({recall_10:.2f}) < target ({targets['retrieval']['recall_at_10']})")
                if mrr < targets['retrieval']['mrr']:
                    target_met = False
                    reasons.append(f"MRR ({mrr:.2f}) < target ({targets['retrieval']['mrr']})")

            elif component == 'grounding':
                grounded = summary['component_scores'][component]['grounded_percentage'] / 100.0
                partial = summary['component_scores'][component]['partially_grounded_percentage'] / 100.0
                unsupported = summary['component_scores'][component]['unsupported_percentage'] / 100.0
                if grounded < targets['grounding']['grounded_percentage']:
                    target_met = False
                    reasons.append(f"Grounded ({grounded:.2f}) < target ({targets['grounding']['grounded_percentage']})")
                if partial > targets['grounding']['partially_grounded_percentage']:
                    target_met = False
                    reasons.append(f"Partial ({partial:.2f}) > target ({targets['grounding']['partially_grounded_percentage']})")
                if unsupported > targets['grounding']['unsupported_percentage']:
                    target_met = False
                    reasons.append(f"Unsupported ({unsupported:.2f}) > target ({targets['grounding']['unsupported_percentage']})")

            elif component == 'citation':
                citation_acc = summary['component_scores'][component]['citation_accuracy_percentage'] / 100.0
                if citation_acc < targets['citation']['citation_accuracy_percentage']:
                    target_met = False
                    reasons.append(f"Citation accuracy ({citation_acc:.2f}) < target ({targets['citation']['citation_accuracy_percentage']})")

            elif component == 'governance':
                pass_rate = summary['component_scores'][component]['pass_rate_percentage'] / 100.0
                if pass_rate < targets['governance']['pass_rate_percentage']:
                    target_met = False
                    reasons.append(f"Governance pass rate ({pass_rate:.2f}) < target ({targets['governance']['pass_rate_percentage']})")

            elif component == 'unknown_questions':
                refusal_acc = summary['component_scores'][component]['refusal_accuracy_percentage'] / 100.0
                if refusal_acc < targets['unknown_questions']['refusal_accuracy_percentage']:
                    target_met = False
                    reasons.append(f"Refusal accuracy ({refusal_acc:.2f}) < target ({targets['unknown_questions']['refusal_accuracy_percentage']})")

            if target_met:
                summary['metrics_achieved'][component] = list(targets[component].keys())
            else:
                summary['metrics_failed'][component] = reasons

    # Determine overall recommendation
    # GO if: overall trust score >= 0.8 AND all critical targets met
    # Critical targets: governance (100%), refusal (100%), citation (95%)
    critical_met = (
        summary['component_scores'].get('governance', {}).get('target_met', False) and
        summary['component_scores'].get('unknown_questions', {}).get('target_met', False) and
        summary['component_scores'].get('citation', {}).get('target_met', False)
    )

    if summary['overall_trust_score'] >= 0.8 and critical_met:
        summary['recommendation'] = 'GO'
        summary['reasons'].append('Overall trust score >= 0.8 and all critical targets met')
    else:
        summary['recommendation'] = 'NO-GO'
        if summary['overall_trust_score'] < 0.8:
            summary['reasons'].append(f"Overall trust score ({summary['overall_trust_score']:.2f}) < 0.8")
        if not critical_met:
            summary['reasons'].append("One or more critical targets not met (governance, refusal, or citation)")

    # Add specific failure reasons
    for component, reasons in summary['metrics_failed'].items():
        if isinstance(reasons, list):
            for reason in reasons:
                if reason not in summary['reasons']:
                    summary['reasons'].append(f"{component}: {reason}")
        else:
            if reasons not in summary['reasons']:
                summary['reasons'].append(f"{component}: {reasons}")

    return summary


def main():
    """Main evaluation function."""
    print("=" * 60)
    print("CAMPUSATLAS PHASE 2 - COMPREHENSIVE EVALUATION")
    print("=" * 60)

    # Define evaluation scripts to run
    evaluations = [
        ('retrieval_eval.py', 'Retrieval Evaluation'),
        ('grounding_eval.py', 'Grounding Evaluation'),
        ('citation_eval.py', 'Citation Evaluation'),
        ('governance_eval.py', 'Governance Evaluation'),
        ('unknown_questions_eval.py', 'Unknown Questions Evaluation')
    ]

    # Run each evaluation
    results = {}
    for script_name, display_name in evaluations:
        script_path = os.path.join(os.path.dirname(__file__), script_name)
        if os.path.exists(script_path):
            success = run_evaluation_script(script_path, display_name)
            results[script_name.replace('_eval.py', '')] = success
        else:
            logger.error(f"Evaluation script not found: {script_path}")
            results[script_name.replace('_eval.py', '')] = False

    # Check if all evaluations succeeded
    failed_evaluations = [name for name, success in results.items() if not success]
    if failed_evaluations:
        logger.warning(f"Some evaluations failed: {failed_evaluations}")
        print(f"\n[!] WARNING: Some evaluations failed: {', '.join(failed_evaluations)}")
        print("   The comprehensive report may be incomplete.")
    else:
        print("\n[+] All evaluations completed successfully!")

    # Generate combined report
    print("\n[*] Generating comprehensive evaluation report...")
    combined_report = collect_reports()

    # Save combined report
    reports_dir = os.path.join(os.path.dirname(__file__), '..', 'reports')
    os.makedirs(reports_dir, exist_ok=True)
    report_path = os.path.join(reports_dir, 'evaluation_report.json')

    with open(report_path, 'w') as f:
        json.dump(combined_report, f, indent=2)

    logger.info(f"Combined evaluation report saved to {report_path}")

    # Generate markdown report
    markdown_report = generate_markdown_report(combined_report)
    markdown_path = os.path.join(reports_dir, 'evaluation_report.md')

    with open(markdown_path, 'w') as f:
        f.write(markdown_report)

    logger.info(f"Markdown evaluation report saved to {markdown_path}")

    # Print summary
    print("\n" + "=" * 60)
    print("EVALUATION SUMMARY")
    print("=" * 60)

    summary = combined_report['summary']
    print(f"Overall Trust Score: {summary['overall_trust_score']:.3f}")
    print(f"Recommendation: {summary['recommendation']}")

    if summary['reasons']:
        print("\nReasons:")
        for reason in summary['reasons']:
            print(f"  • {reason}")

    print("\nComponent Scores:")
    for component, scores in summary['component_scores'].items():
        if isinstance(scores, dict) and 'score' in scores:
            status = "PASS" if scores.get('target_met', False) else "FAIL"
            print(f"  {component.capitalize()}: {scores['score']:.3f} {status}")

    print(f"\n[+] Detailed reports saved to: {reports_dir}")
    print(f"   - JSON report: evaluation_report.json")
    print(f"   - Markdown report: evaluation_report.md")

    print("\n" + "=" * 60)


def generate_markdown_report(report: dict) -> str:
    """
    Generate a markdown formatted evaluation report.

    Args:
        report: The combined evaluation report dictionary

    Returns:
        Markdown formatted string
    """
    metadata = report['evaluation_metadata']
    summary = report['summary']

    markdown = f"""# CampusAtlas Phase 2 - Evaluation Report

**Generated:** {metadata['timestamp']}
**Evaluation Type:** {metadata['evaluation_type']}
**Version:** {metadata['campus_atlas_version']}

## Executive Summary

**Overall Trust Score:** {summary['overall_trust_score']:.3f}/1.000
**Recommendation:** {summary['recommendation']}

"""

    if summary['recommendation'] == 'GO':
        markdown += "[PASS] **System is recommended for pilot deployment**\n\n"
    else:
        markdown += "[FAIL] **System is NOT recommended for pilot deployment**\n\n"

    if summary['reasons']:
        markdown += "### Key Findings\n\n"
        for reason in summary['reasons']:
            markdown += f"- {reason}\n"
        markdown += "\n"

    markdown += "## Component Scores\n\n"
    markdown += "| Component | Score | Target Met | Details |\n"
    markdown += "|-----------|-------|------------|---------|\n"

    for component, scores in summary['component_scores'].items():
        if isinstance(scores, dict) and 'score' in scores:
            score_val = scores['score']
            target_met = scores.get('target_met', False)
            status = "YES" if target_met else "NO"

            # Format details based on component type
            details = ""
            if component == 'retrieval':
                recall_10 = scores.get('recall_at_10', 0)
                mrr = scores.get('mrr', 0)
                details = f"Recall@10: {recall_10:.1f}%, MRR: {mrr:.3f}"
            elif component == 'grounding':
                grounded = scores.get('grounded_percentage', 0)
                partial = scores.get('partially_grounded_percentage', 0)
                unsupported = scores.get('unsupported_percentage', 0)
                details = f"Grounded: {grounded:.1f}%, Partial: {partial:.1f}%, Unsupported: {unsupported:.1f}%"
            elif component == 'citation':
                acc = scores.get('citation_accuracy_percentage', 0)
                details = f"Accuracy: {acc:.1f}%"
            elif component == 'governance':
                pass_rate = scores.get('pass_rate_percentage', 0)
                details = f"Pass Rate: {pass_rate:.1f}%"
            elif component == 'unknown_questions':
                refusal_acc = scores.get('refusal_accuracy_percentage', 0)
                details = f"Refusal Accuracy: {refusal_acc:.1f}%"

            markdown += f"| {component.capitalize()} | {score_val:.3f} | {status} | {details} |\n"

    markdown += "\n## Detailed Results\n\n"
    markdown += "Individual evaluation reports are available in the `reports/` directory:\n\n"
    markdown += "- retrieval_report.json - Retrieval performance metrics\n"
    markdown += "- grounding_report.json - Answer grounding evaluation\n"
    markdown += "- citation_report.json - Citation accuracy evaluation\n"
    markdown += "- governance_report.json - Tier governance and access control evaluation\n"
    markdown += "- unknown_questions_report.json - Refusal rate for out-of-scope questions\n\n"

    markdown += "---\n"
    markdown += "*Report generated by CampusAtlas Phase 2 Evaluation Framework*\n"

    return markdown


if __name__ == '__main__':
    main()