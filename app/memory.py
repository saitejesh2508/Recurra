"""Hindsight is the only memory layer. No fallback: failures raise."""
import os
from hindsight_client import Hindsight

class MemoryDown(Exception): pass

class Memory:
    def _call(self, fn):
        c = None
        try:
            c = Hindsight(base_url=os.environ["HINDSIGHT_URL"], api_key=os.getenv("HINDSIGHT_API_KEY"), timeout=60)
            return fn(c)
        except Exception as e:
            raise MemoryDown(f"Hindsight failed: {type(e).__name__}") from e
        finally:
            if c: c.close()

    def retain(self, team, doc_id, text, service):
        self._call(lambda c: c.retain(bank_id=f"recurra-{team}", content=text, document_id=doc_id,
                   context="verified production incident", tags=[f"service:{service}"]))

    def recall(self, team, query):
        r = self._call(lambda c: c.recall(bank_id=f"recurra-{team}", query=query[:1500], max_tokens=3000))
        return [{"id": x.document_id, "text": x.text} for x in r.results]
