#!/usr/bin/env python3
"""Print @dataainews agent organisation status (departments/replicas/caps)."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from agents.core import AgentOrg
from agents.hf import registry as hf_registry
if __name__ == "__main__":
    print(json.dumps({"org": AgentOrg().status(), "huggingface": hf_registry()},
                     indent=2))
