"""Main entry point for the HarmonyOS automated testing agent.

Usage:
    python -m my_agent.main --test-file my_agent/test_cases/accounting_app.yaml --api-key YOUR_KEY

    Or set environment variable:
        export GLM_API_KEY=your_key
        python -m my_agent.main --test-file my_agent/test_cases/accounting_app.yaml
"""

import argparse
import os
import sys

from my_agent.config.model_config import ModelConfig
from my_agent.core.test_agent import AgentConfig
from my_agent.core.test_runner import TestRunner
from my_agent.device.hdc_device import HDCDevice, DeviceConfig
from my_agent.model.glm_client import GLMClient
from my_agent.report.reporter import Reporter
from my_agent.testcase.parser import parse_yaml


def main():
    parser = argparse.ArgumentParser(description="鸿蒙 App 自动测试 Agent")
    parser.add_argument(
        "--test-file",
        type=str,
        default="my_agent/test_cases/accounting_app.yaml",
        help="测试用例 YAML 文件路径",
    )
    parser.add_argument("--api-key", type=str, default=None, help="智谱 GLM API Key")
    parser.add_argument(
        "--base-url",
        type=str,
        default="https://open.bigmodel.cn/api/paas/v4",
        help="GLM API base URL",
    )
    parser.add_argument("--model", type=str, default="glm-4v-plus", help="模型名称")
    parser.add_argument("--device-id", type=str, default=None, help="HDC 设备 ID")
    parser.add_argument("--max-steps", type=int, default=50, help="每个测试用例最大步数")
    parser.add_argument(
        "--output-dir", type=str, default="output", help="输出目录（截图、报告）"
    )
    args = parser.parse_args()

    # Resolve API key
    api_key = args.api_key or os.environ.get("GLM_API_KEY", "")
    if not api_key:
        print("错误: 请通过 --api-key 参数或 GLM_API_KEY 环境变量提供智谱 API Key")
        sys.exit(1)

    # Parse test suite
    print(f"加载测试用例: {args.test_file}")
    suite = parse_yaml(args.test_file)
    print(f"  应用: {suite.app_name}")
    print(f"  包名: {suite.bundle_name}")
    print(f"  用例数: {len(suite.test_cases)}")

    # Initialize components
    device = HDCDevice(DeviceConfig(device_id=args.device_id))
    model_client = GLMClient(ModelConfig(
        base_url=args.base_url,
        api_key=api_key,
        model_name=args.model,
    ))
    agent_config = AgentConfig(
        max_steps=args.max_steps,
        screenshot_dir=os.path.join(args.output_dir, "screenshots"),
    )
    reporter = Reporter(output_dir=os.path.join(args.output_dir, "reports"))

    # Run tests
    runner = TestRunner(
        device=device,
        model_client=model_client,
        agent_config=agent_config,
    )

    results = runner.run_suite(suite)

    # Generate reports
    html_path = reporter.generate(results, suite_name=f"{suite.app_name} 自动测试报告")
    json_path = reporter.generate_json(results, suite_name=suite.app_name)
    print(f"\nHTML 报告: {html_path}")
    print(f"JSON 报告: {json_path}")


if __name__ == "__main__":
    main()
