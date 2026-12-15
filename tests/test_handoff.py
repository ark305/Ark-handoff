import unittest
from unittest.mock import AsyncMock
from types import SimpleNamespace
from app import ask


def memory(*results):
    return SimpleNamespace(
        SearchType=SimpleNamespace(CHUNKS="chunks", GRAPH_COMPLETION="graph"),
        search=AsyncMock(side_effect=[["Alder & Pine → has launch notes"], *results]),
    )


class HandoffTest(unittest.IsolatedAsyncioTestCase):
    async def test_cites_both_and_does_not_ask_twice(self):
        client = memory(
            [{"text": "Source: client-chat.md\nReceived: sample photos."}],
            [{"text": "Source: launch-notes.md\nNeeded: quote routing.\nNeeded: sample photos."}],
        )
        result = await ask("Are we ready?", client)
        self.assertEqual(client.search.await_count, 3)
        self.assertTrue(client.search.await_args_list[0].kwargs["only_context"])
        self.assertEqual(result["received"], ["sample photos"])
        self.assertEqual(result["needed"], ["quote routing"])
        self.assertNotIn("sample photos", result["draft"])
        self.assertEqual(list(result["evidence"]), ["client-chat.md", "launch-notes.md"])

    async def test_no_memory_no_answer(self):
        client = memory([], [])
        result = await ask("Are we ready?", client)
        self.assertEqual(result["status"], "Cannot verify")
        self.assertNotIn("draft", result)

    async def test_no_graph_no_answer(self):
        client = memory("irrelevant")
        client.search.side_effect = [[]]
        result = await ask("Are we ready?", client)
        self.assertEqual(result["status"], "Cannot verify")
        self.assertEqual(client.search.await_count, 1)

    async def test_wrong_source_is_not_used(self):
        client = memory(
            ["Source: unrelated.md\nReceived: a customer list."],
            ["Source: launch-notes.md\nNeeded: quote routing."],
        )
        result = await ask("Are we ready?", client)
        self.assertEqual(result["status"], "Cannot verify")
        self.assertEqual(result["received"], [])


if __name__ == "__main__":
    unittest.main()
