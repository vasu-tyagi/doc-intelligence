# Test Cases

These tests are defined before implementation. They should be implemented alongside each feature.

## Upload And Ingestion

### Happy path: upload a text PDF with default extraction

- Given a text PDF with known content on page 1.
- When the user uploads it with the default extraction route.
- Then the backend accepts the file.
- And extracted page records include page 1 text.
- And chunks are written to ChromaDB.
- And every stored chunk has `page_number`, `source`, `chunk_id`, and `extraction_route` metadata.

### Failure: non-PDF upload

- Given a `.txt` file or a file with a non-PDF content type.
- When the user uploads it.
- Then the backend rejects it with a clear 400 response.
- And no chunks are stored.

### Failure: empty PDF text

- Given a PDF that produces no extractable text.
- When ingestion runs.
- Then the backend returns a clear failure response.
- And the response explains that scanned PDFs or empty text are not supported in the core app.

## Extraction Routes

### Happy path: default route uses LlamaIndex PDF reader

- Given the extraction route is `default`.
- When ingestion runs.
- Then the LlamaIndex PDF reader path is used.
- And chunk metadata includes `extraction_route=default`.

### Happy path: complex route uses OpenDataLoader when available

- Given the extraction route is `complex`.
- And OpenDataLoader is installed and works.
- When ingestion runs.
- Then the OpenDataLoader module is used.
- And chunk metadata includes `extraction_route=complex`.

### Failure path: complex route falls back to PyMuPDF

- Given the extraction route is `complex`.
- And OpenDataLoader raises an import, setup, Java, or runtime error.
- When ingestion runs.
- Then the isolated extraction module catches the failure.
- And PyMuPDF extracts the PDF text.
- And the rest of the pipeline receives the same page-text shape.
- And chunk metadata records that fallback extraction was used.

## Chunking

### Chunking parameters are fixed

- Given extracted page text longer than one chunk.
- When chunking runs.
- Then LlamaIndex SentenceSplitter is configured with `chunk_size=800`.
- And it is configured with `chunk_overlap=100`.

### Page metadata is preserved

- Given a PDF with different known text on page 1 and page 2.
- When ingestion and chunking run.
- Then chunks from page 1 have `page_number=1`.
- And chunks from page 2 have `page_number=2`.
- And no chunk loses its source filename.

### Page-boundary chunk uses start page

- Given extracted text where a chunk starts on page 2 and continues onto page 3.
- When chunking runs.
- Then the spanning chunk has `page_number=2`.
- And the chunk is not split only because it crossed from page 2 to page 3.

### Chunk ids are present and unique

- Given a PDF that creates multiple chunks.
- When chunks are stored.
- Then every chunk has a `chunk_id`.
- And no two chunks for the same document share a `chunk_id`.

## Querying

### Happy path: in-document question returns answer with citation

- Given a PDF has been ingested.
- And it contains a clear answer on page 2.
- When the user asks a question answered by that page.
- Then retrieval returns top 3 chunks.
- And the top score meets the threshold.
- And the LLM is called with only retrieved context.
- And the response includes an answer, page 2 citation, and source chunk id.

### Unknown path: off-document question does not call the LLM

- Given a PDF has been ingested.
- And the user asks a question not answered by the document.
- When the top retrieved score is below the tuned threshold.
- Then the backend returns `I couldn't find this in the document.`
- And the LLM call count remains zero for that request.
- And the response is marked as an unknown-answer result.

### Prompt guard: weak context should not invent an answer

- Given retrieved chunks pass the score gate but do not contain a complete answer.
- When the LLM is called.
- Then the system prompt instructs it to answer only from context.
- And the response should say the answer cannot be found rather than using outside knowledge.

## Logging

### Query log records required fields

- Given any query request.
- When the response is returned.
- Then the log file contains the user query.
- And it contains retrieved chunk IDs.
- And it contains the unknown-answer flag.
- And it contains latency from query to answer.
- And it contains the top retrieval similarity score.

### Unknown query logging

- Given an off-document query below the score threshold.
- When the canned response is returned.
- Then the log marks `unknown=true`.
- And the log contains the user query, retrieved chunk IDs, unknown-answer flag, latency from query to answer, and top retrieval similarity score.

### Threshold tuning is recorded

- Given a tuning run with known-answerable and known-unanswerable questions.
- When the logged top retrieval similarity scores are reviewed.
- Then `LEARNINGS.md` records the chosen threshold.
- And `LEARNINGS.md` records the observed score range for answerable questions.
- And `LEARNINGS.md` records the observed score range for unanswerable questions.

## Frontend

### Upload controls are visible

- Given the user opens the app.
- Then the page shows a PDF file input.
- And it shows an extraction route toggle.
- And the default selected route is the LlamaIndex route.

### Query controls are disabled until ingestion

- Given no PDF has been ingested.
- When the user opens the app.
- Then the question input or submit action is disabled or returns a clear message.
- And after a successful upload, the user can submit a question.

## Sample Questions And Answers (real run)

These are real questions asked against a real document through the running app
(live Gemini embeddings and Gemini Flash LLM). The document is a 9-page Terms and
Conditions template (`uploads/test.pdf`), ingested with the Standard LlamaIndex
route into 7 chunks. Scores are the top retrieval similarity; the threshold is
0.45. Answers are quoted as returned, lightly trimmed.

### Answerable (score above threshold, LLM answers from context)

1. Q: What does the term "Affiliate" mean in these Terms?
   - A: An entity that controls, is controlled by, or is under common control with
     a party, where "control" means ownership of 50% or more of the shares, equity
     interest, or other securities entitled to vote for managing authority.
   - Top score: 0.4876. Citations: pages 7, 6, 1.

2. Q: How many days notice is given before material changes to the Terms take effect?
   - A: At least 30 days' notice is given before material changes take effect.
   - Top score: 0.5409. Citations: pages 9, 7, 3.

3. Q: What information might I be asked to provide when placing an order for products?
   - A: Your name, email, phone number, credit card number, the expiration date of
     your credit card, your billing address, and your shipping information.
   - Top score: 0.5379. Citations: pages 5, 1, 2.

4. Q: Under what circumstances can the Company terminate my account?
   - A: For any reason whatsoever, including without limitation if you breach the
     Terms and Conditions.
   - Top score: 0.5241. Citations: pages 3, 6, 2.

5. Q: What does the document say about content backups and possible data loss?
   - A: Regular backups are performed but the Company does not guarantee there will
     be no loss or corruption, is not liable for the integrity of Content, and you
     agree to keep an independent copy.
   - Top score: 0.5671. Citations: pages 3, 2, 7.

6. Q: What is the minimum age required to use the Service?
   - A: "I cannot find the minimum age required to use the Service in the provided
     document."
   - Top score: 0.5186 (gate passed, LLM was called). Citations: pages 2, 6, 3.
   - Honest note: the document does state "You represent that you are over the age
     of 18" on page 2, but that exact sentence was not present in the three
     retrieved chunks, so the context-only prompt made the model decline rather
     than answer from outside knowledge. This shows the second-layer prompt guard
     working, and it is a genuine retrieval limitation: a fact can be in the
     document but miss the top-3 retrieval window.

### Unanswerable (score below threshold, the gate fires, LLM is not called)

7. Q: What is the capital city of Japan?
   - A: "I couldn't find this in the document." Top score: 0.3919.

8. Q: Who won the FIFA World Cup in 2018?
   - A: "I couldn't find this in the document." Top score: 0.3905.

9. Q: What is the boiling point of mercury?
   - A: "I couldn't find this in the document." Top score: 0.3836.

The answerable scores (0.4876 to 0.5671) sit above the threshold and the
unanswerable scores (0.3836 to 0.3919) sit below it, a clean separation around the
0.45 gate on this document.
