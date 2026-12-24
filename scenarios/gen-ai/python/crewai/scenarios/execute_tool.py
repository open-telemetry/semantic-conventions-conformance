# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Conformance scenario: CrewAI tool executed directly outside an agent."""

from crewai.tools import BaseTool


class AddTool(BaseTool):
    name: str = "add"
    description: str = "Add two integers."

    def _run(self, left: int, right: int) -> str:
        return str(left + right)


AddTool().run(left=2, right=3)
