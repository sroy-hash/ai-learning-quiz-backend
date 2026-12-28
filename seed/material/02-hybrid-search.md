# Hybrid search

## Two ways to search

Semantic search compares embeddings and finds passages with a similar meaning, even when they use different words. It can miss exact names, error codes and abbreviations.

Keyword search looks for the words themselves. It is strong for exact terms, but it misses a passage that says the same thing in other words. PostgreSQL offers keyword search through a tsvector column with a GIN index.

Hybrid search runs both searches and combines the two result lists. This way a question about the meaning and a question about an exact term both find the right passage.

## Combining the lists

The two searches give scores on different scales, so the scores cannot simply be added. Reciprocal rank fusion solves this by using only the position of a passage in each list. A passage at rank r receives 1 / (k + r) points from each list, and the points are summed.

The constant k is usually 60. A larger k makes the difference between the first and the later ranks smaller. A passage that appears in both lists normally ends up above a passage that appears in only one.

## From search results to the answer

The search first collects the top 20 passages. The best 5 passages are then given to the language model as context. Sending too many passages costs more and can distract the model from the important one.

The search is always limited to one course. A learner must never see a passage from a course they are not enrolled in. The limit is part of the database query and does not depend on the language model.
