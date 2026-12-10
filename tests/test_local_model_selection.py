import sys
from pathlib import Path
from unittest.mock import patch, Mock
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import pipeline

def test_ollama_selector_falls_back_to_next_local_model():
    failed=Mock()
    failed.raise_for_status.side_effect=RuntimeError("first model unavailable")
    succeeded=Mock()
    succeeded.raise_for_status.return_value=None
    succeeded.json.return_value={"message":{"content":'{"stories": [], "cover_subtitle":"test"}'}}
    with patch.dict("os.environ",{"CAROUSEL_MODELS":"qwen3:4b,granite3.3:2b","OLLAMA_HOST":"http://localhost:11434"}):
        with patch.object(pipeline.requests,"post",side_effect=[failed,succeeded]) as post:
            result=pipeline.ollama_select([], "2026-12-11")
    assert result["_model_used"]=="granite3.3:2b"
    assert post.call_count==2

def test_ollama_selector_rejects_empty_model_chain():
    with patch.dict("os.environ",{"CAROUSEL_MODELS":""}):
        try:
            pipeline.ollama_select([], "2026-12-11")
        except pipeline.PipelineError as exc:
            assert "No local open models" in str(exc)
        else:
            raise AssertionError("Expected no-model configuration to fail closed")
