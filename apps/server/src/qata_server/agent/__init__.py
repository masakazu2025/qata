"""qata-agent を呼ぶ。口は contracts/qata-agent/openapi.yaml。

図や表は docs/design/agent-client.md。
"""

from .client import AgentClient
from .url import DEFAULT_AGENT_URL, normalize_agent_url

__all__ = ["DEFAULT_AGENT_URL", "AgentClient", "normalize_agent_url"]
