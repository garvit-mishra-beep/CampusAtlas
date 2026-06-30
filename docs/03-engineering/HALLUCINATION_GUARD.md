# Hallucination Guard Specifications

## 1. Retrieval-First Enforcement
Generative answers are blocked from containing assumptions. The system prompt restricts model output to the provided context.

## 2. The Golden Rule
If the retrieved context list is empty, or if the reranker score falls below a threshold of `0.35`, the system immediately returns:
`"Information not found in the university knowledge base."`

## 3. Concurrent Per-Sentence Entailment Checks
To prevent slow sequential validation blocks on streamed answers:

```
[vLLM Response Stream] ----> Sentence Buffer ----> [Sentence Extracted]
                                                         |
                                 +-----------------------+-----------------------+
                                 | (Runs concurrently with streaming generation) |
                                 v                                               v
                      [Entailment Model Call 1]                       [Entailment Model Call 2]
                                 |                                               |
                                 v                                               v
                        {Contradicts/Neutral}                                {Entails}
                                 |                                               |
                                 v                                               v
                       [Block output / Stream                         [Send sentence to client]
                        Golden Rule String]
```

If the sentence returns `contradicts` or `neutral` against the retrieved context, the stream is halted and the output is overwritten with the Golden Rule message.
