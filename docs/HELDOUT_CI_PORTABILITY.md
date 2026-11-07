# Frozen launcher test portability

The first hosted core runs on frozen commit 839b8ca failed three newly added
selection tests, while 661 core tests passed and the inspector/R-L jobs passed.
The frozen product task file was physically CRLF on the experiment laptop, but
Git's existing JSONL attributes store and check out LF. Its recorded raw SHA-256
therefore differs from a normal Linux checkout without any JSON content change.

This follow-up changes tests only. Temporary fixtures reconstruct the recorded
physical representation only if the complete file SHA-256 matches the original
manifest. They still exercise the production selection function and all negative
cases. An additional regression verifies that production selection rejects an
LF-normalized version of the CRLF-recorded file. No digest check is relaxed and
no task, model, prompt, frozen plan or launcher is modified.

The correction is prepared in a separate checkout. The active experiment stays
on its original v1-freeze commit and bytes; its tag must not move. Subsequent
analysis/reproduction must preserve the original physical snapshots or reconstruct
their exact recorded bytes rather than quietly replacing the manifest hashes.
