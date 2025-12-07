from llm.topic_guard import is_allowed, guard_prompt, BLOCK_MESSAGE
import pytest

def test_allowed():
    assert is_allowed('Check pod status and scaling recommendations')

def test_blocked():
    with pytest.raises(ValueError) as e:
        guard_prompt('Tell me a joke about cooking')
    assert BLOCK_MESSAGE in str(e.value)
