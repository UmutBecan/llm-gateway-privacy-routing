# Failure log

Real failures that shaped this design. Written the way an incident review is written: what happened, how it was found, what changed.

## 2026-12-12: sensitive requests fell through to the cloud when the local model was down

**Setting.** A personal assistant I run at home sends chat requests through a gateway. Requests that match sensitive patterns go to a self-hosted model first; everything else goes to a chain of cloud providers.

**What was wrong.** "First" meant first in the order, not "only". When the local model timed out, the loop moved on to the next provider in the list, which was a cloud provider. Known patterns (IDs, IBANs) were masked before sending, but the rest of the sensitive message still left the network. Choosing a cloud model by hand had the same effect.

**How it was found.** Not by an incident. A regulatory-alignment review asked "what happens to a sensitive request when the local model is down?" I wrote a canary test with mocked providers and synthetic values instead of answering from memory. Result: **3 of 7 cases passed**; in 4 cases the request reached a cloud provider.

**Fix.**
1. Sensitive requests may only be sent to local providers. If none answers, the request is refused and the user is told it was not sent.
2. Checksum-valid identifiers count as sensitive even without a keyword.
3. If the classifier raises, the request is treated as sensitive.

After the fix: **7 of 7**. The change was deployed with a backup of the previous version and a rollback path.

**Lesson.** A fallback chain is a policy decision, not a reliability detail. Every fallback path needs a test that asks what data it is allowed to carry. That test is now `test_canary_egress` in this repository, and invariants I1 to I3 in [details](details.md#guarantees-each-with-a-test).
