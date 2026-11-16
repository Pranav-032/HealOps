"""
Chaos Sandbox sub-package containing test target applications and controlled fault injection routines.
"""

try:
    from backend.module_3_action_engine.chaos_sandbox.chaos_injector import ChaosInjector
except ImportError:
    from module_3_action_engine.chaos_sandbox.chaos_injector import ChaosInjector

__all__ = ["ChaosInjector"]
