"""ADLC harness: the deterministic checks behind each delivery gate.

The same functions run on a developer's machine (called by agent skills) and in
Jenkins, so a skipped skill never means a skipped gate.
"""

__version__ = "0.1.0"
