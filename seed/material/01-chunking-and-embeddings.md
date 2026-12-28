# Chunking and embeddings

## Why documents are split

A language model can only read a limited amount of text at once. A course document is therefore split into small passages called chunks. In this course a chunk holds at most 800 tokens. A token is a piece of a word; one English word is about 1.3 tokens on average.

Neighbouring chunks share an overlap of 120 tokens. The overlap keeps a sentence that falls on the border readable in at least one of the two chunks. Without an overlap, an answer that spans the border can be lost.

Chunks should follow the structure of the document. Splitting at headings and paragraphs keeps one idea together. Splitting in the middle of a table or a code example makes the passage hard to understand.

## What an embedding is

An embedding is a list of numbers that represents the meaning of a text. Texts with a similar meaning get vectors that point in a similar direction. In this course every embedding has 1536 numbers.

The similarity of two embeddings is measured with cosine similarity. A cosine similarity of 1 means the two vectors point in the same direction. A value near 0 means the texts have little to do with each other.

The question of a learner and the chunks of a document must be embedded with the same model. Vectors from two different models cannot be compared. When the embedding model is changed, every document has to be embedded again.

## Where embeddings are stored

The chunks and their embeddings are stored in PostgreSQL with the pgvector extension. An HNSW index makes the nearest-neighbour search fast. The index is approximate, which means it can miss a close vector in exchange for speed.
