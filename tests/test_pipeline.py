"""Service boundaries run without API keys or a persistent vector database."""
import sys
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python_backend"))
from undertone import UnderTone
from answer_verifier import AnswerVerifier, VerifyResult
from langchain_core.runnables import RunnableLambda


class PipelineTest(unittest.TestCase):
    def test_web_request_reaches_async_agents_and_returns_json(self):
        context = {"retrieved_memories": [], "conversation_context": "hello"}
        answers = {"recommendations": {}}
        recommendations = {name: [{"text": "추천"}] for name in
                           ("fact_based", "person_based", "context_based")}
        payload = {"draft": "생일에 뭐 해?", "k": 99,
                   "metadata": {"id": "speaker"},
                   "recent_messages": [{"message_id": "m1", "text": "hello"}]}
        with patch("undertone.get_context", return_value=context) as retrieve, \
             patch("undertone.get_answer", new_callable=AsyncMock, return_value=answers) as generate, \
             patch("undertone.verify_answer", new_callable=AsyncMock,
                   return_value={"recommendations": recommendations}) as verify:
            result = UnderTone().recommend_from_draft(payload)
        request = retrieve.call_args.args[0]
        self.assertEqual(request["id"], "speaker")
        self.assertEqual(request["k"], 10)
        self.assertEqual(request["recent_messages"], payload["recent_messages"])
        generate.assert_awaited_once_with(request, context)
        verify.assert_awaited_once_with(answers, t=10)
        self.assertTrue(result["ok"])
        self.assertEqual(result["recommendations"], recommendations)
        self.assertEqual(payload["k"], 99)

    def test_completed_message_is_forwarded_to_memory(self):
        payload = {"message": {"id": "m1"}}
        with patch("undertone.update_memories", return_value={"ok": True}) as update:
            self.assertTrue(UnderTone().update_rag_filesystem(payload)["ok"])
        update.assert_called_once_with(payload)

    def test_verifier_selects_highest_score_and_falls_back_below_threshold(self):
        class Judge:
            def with_structured_output(self, schema):
                return RunnableLambda(lambda _: VerifyResult(score=[0.1, 0.2]))
        judge = Judge()
        state = {"draft": "hi", "id": "me", "conversation_context": "",
                 "recommendations": {name: [{"text": "first"}, {"text": "second"}]
                                     for name in ("fact_based", "person_based", "context_based")}}
        result = AnswerVerifier(judge, judge, judge).invoke(state, t=1, threshold=0.3)
        for items in result["recommendations"].values():
            self.assertEqual(items, [{"text": "second"}])
