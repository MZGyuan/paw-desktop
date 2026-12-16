# Architecture

PKS stores originals (archival copy or authorized reference), SQLite metadata/FTS5, and reproducible derived text/chunks separately under `data/`. The local API binds to `127.0.0.1`. Retrieval filters permissions before keyword/vector ranking, then fuses ranks with reciprocal-rank style scoring. Citations point to a chunk and retained original reference.

V0.1 implements a deterministic hash-vector **lexical fallback** to avoid unapproved model downloads. Its candidate filter requires token overlap so hashing collisions cannot be presented as semantic evidence. FastEmbed + Qdrant Local are prepared integration decisions, not installed or claimed as active.