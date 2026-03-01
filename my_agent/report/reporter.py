"""Test report generator — produces HTML reports from test results."""

import json
import os
import base64
from datetime import datetime
from pathlib import Path
from typing import Any

from my_agent.testcase.models import TestResult, TestStatus


class Reporter:
    """Generates HTML test reports with embedded screenshots."""

    def __init__(self, output_dir: str = "output/reports"):
        self.output_dir = output_dir
        Path(output_dir).mkdir(parents=True, exist_ok=True)

    def generate(self, results: list[TestResult], suite_name: str = "") -> str:
        """Generate an HTML report and return its file path."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"report_{timestamp}.html"
        filepath = os.path.join(self.output_dir, filename)

        passed = sum(1 for r in results if r.status == TestStatus.PASSED)
        failed = sum(1 for r in results if r.status == TestStatus.FAILED)
        errors = sum(1 for r in results if r.status == TestStatus.ERROR)
        total = len(results)
        total_duration = sum(r.duration_seconds for r in results)

        test_rows = []
        for r in results:
            status_class = {
                TestStatus.PASSED: "passed",
                TestStatus.FAILED: "failed",
                TestStatus.ERROR: "error",
            }.get(r.status, "pending")

            status_label = {
                TestStatus.PASSED: "PASS",
                TestStatus.FAILED: "FAIL",
                TestStatus.ERROR: "ERROR",
                TestStatus.PENDING: "PENDING",
            }.get(r.status, "???")

            # Build steps detail
            steps_html = self._build_steps_html(r)

            test_rows.append(
                f"""
                <tr class="{status_class}">
                    <td>{r.test_case.id}</td>
                    <td>{r.test_case.name}</td>
                    <td><span class="badge {status_class}">{status_label}</span></td>
                    <td>{r.duration_seconds:.1f}s</td>
                    <td>{len(r.steps)}</td>
                    <td class="message">{r.message}</td>
                </tr>
                <tr class="steps-row">
                    <td colspan="6">{steps_html}</td>
                </tr>
                """
            )

        html = _HTML_TEMPLATE.format(
            suite_name=suite_name or "鸿蒙 App 自动测试报告",
            timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            total=total,
            passed=passed,
            failed=failed,
            errors=errors,
            pass_rate=f"{passed/total*100:.1f}" if total > 0 else "0",
            total_duration=f"{total_duration:.1f}",
            test_rows="\n".join(test_rows),
        )

        with open(filepath, "w", encoding="utf-8") as f:
            f.write(html)

        print(f"测试报告已生成: {filepath}")
        return filepath

    def generate_json(self, results: list[TestResult], suite_name: str = "") -> str:
        """Generate a JSON report and return its file path."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"report_{timestamp}.json"
        filepath = os.path.join(self.output_dir, filename)

        data: dict[str, Any] = {
            "suite_name": suite_name,
            "timestamp": datetime.now().isoformat(),
            "summary": {
                "total": len(results),
                "passed": sum(1 for r in results if r.status == TestStatus.PASSED),
                "failed": sum(1 for r in results if r.status == TestStatus.FAILED),
                "errors": sum(1 for r in results if r.status == TestStatus.ERROR),
            },
            "results": [],
        }

        for r in results:
            data["results"].append({
                "id": r.test_case.id,
                "name": r.test_case.name,
                "status": r.status.value,
                "message": r.message,
                "duration_seconds": r.duration_seconds,
                "steps": [
                    {
                        "index": s.step_index,
                        "action": s.action,
                        "thinking": s.thinking,
                        "success": s.success,
                        "message": s.message,
                        "screenshot_path": s.screenshot_path,
                    }
                    for s in r.steps
                ],
            })

        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

        return filepath

    def _build_steps_html(self, result: TestResult) -> str:
        if not result.steps:
            return "<p>无执行步骤记录</p>"

        items = []
        for s in result.steps:
            action_str = json.dumps(s.action, ensure_ascii=False) if s.action else "N/A"
            status = "ok" if s.success else "err"

            screenshot_tag = ""
            if s.screenshot_path and os.path.exists(s.screenshot_path):
                screenshot_tag = (
                    f'<img src="file://{os.path.abspath(s.screenshot_path)}" '
                    f'class="screenshot-thumb" alt="step {s.step_index}" />'
                )

            items.append(
                f"""<div class="step {status}">
                    <strong>步骤 {s.step_index}</strong>
                    <span class="step-status">[{status.upper()}]</span>
                    <div class="step-action">动作: {action_str}</div>
                    <div class="step-thinking">思考: {s.thinking[:300]}</div>
                    {screenshot_tag}
                </div>"""
            )
        return "\n".join(items)


_HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{suite_name}</title>
<style>
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  body {{ font-family: -apple-system, "Helvetica Neue", Arial, sans-serif; background: #f5f7fa; color: #333; padding: 24px; }}
  .container {{ max-width: 1200px; margin: 0 auto; }}
  h1 {{ font-size: 24px; margin-bottom: 8px; }}
  .meta {{ color: #666; margin-bottom: 24px; font-size: 14px; }}

  .summary {{ display: flex; gap: 16px; margin-bottom: 24px; }}
  .summary .card {{ flex: 1; background: #fff; border-radius: 8px; padding: 16px; text-align: center; box-shadow: 0 1px 3px rgba(0,0,0,0.08); }}
  .summary .card .num {{ font-size: 32px; font-weight: 700; }}
  .summary .card .label {{ font-size: 13px; color: #888; margin-top: 4px; }}
  .card.pass .num {{ color: #22c55e; }}
  .card.fail .num {{ color: #ef4444; }}
  .card.error .num {{ color: #f59e0b; }}
  .card.total .num {{ color: #3b82f6; }}

  table {{ width: 100%; border-collapse: collapse; background: #fff; border-radius: 8px; overflow: hidden; box-shadow: 0 1px 3px rgba(0,0,0,0.08); }}
  th {{ background: #f8fafc; text-align: left; padding: 12px 16px; font-size: 13px; color: #666; border-bottom: 1px solid #e2e8f0; }}
  td {{ padding: 12px 16px; border-bottom: 1px solid #f1f5f9; font-size: 14px; }}
  tr.passed td {{ border-left: 3px solid #22c55e; }}
  tr.failed td {{ border-left: 3px solid #ef4444; }}
  tr.error td  {{ border-left: 3px solid #f59e0b; }}

  .badge {{ display: inline-block; padding: 2px 10px; border-radius: 12px; font-size: 12px; font-weight: 600; }}
  .badge.passed {{ background: #dcfce7; color: #166534; }}
  .badge.failed {{ background: #fee2e2; color: #991b1b; }}
  .badge.error  {{ background: #fef3c7; color: #92400e; }}

  .message {{ max-width: 300px; word-break: break-word; }}

  .steps-row td {{ padding: 8px 16px; background: #fafbfc; }}
  .step {{ padding: 8px 0; border-bottom: 1px dashed #e2e8f0; font-size: 13px; }}
  .step:last-child {{ border-bottom: none; }}
  .step-status {{ font-weight: 600; }}
  .step.ok .step-status {{ color: #22c55e; }}
  .step.err .step-status {{ color: #ef4444; }}
  .step-action, .step-thinking {{ color: #555; margin-top: 2px; word-break: break-all; }}
  .screenshot-thumb {{ display: block; max-width: 200px; margin-top: 6px; border: 1px solid #e2e8f0; border-radius: 4px; }}
</style>
</head>
<body>
<div class="container">
  <h1>{suite_name}</h1>
  <div class="meta">生成时间: {timestamp} &nbsp;|&nbsp; 总耗时: {total_duration}s</div>

  <div class="summary">
    <div class="card total"><div class="num">{total}</div><div class="label">总计</div></div>
    <div class="card pass"><div class="num">{passed}</div><div class="label">通过</div></div>
    <div class="card fail"><div class="num">{failed}</div><div class="label">失败</div></div>
    <div class="card error"><div class="num">{errors}</div><div class="label">错误</div></div>
    <div class="card"><div class="num">{pass_rate}%</div><div class="label">通过率</div></div>
  </div>

  <table>
    <thead>
      <tr><th>ID</th><th>名称</th><th>状态</th><th>耗时</th><th>步数</th><th>信息</th></tr>
    </thead>
    <tbody>
      {test_rows}
    </tbody>
  </table>
</div>
</body>
</html>
"""
