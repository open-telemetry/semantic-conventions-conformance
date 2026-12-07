---
applyTo: "tools/java/scenario-support/src/test/**"
---

# Java FIFO gate tests

- Linux tests of the Java gate handshake use a real FIFO with a concurrent writer and cover both a valid release and writer closure without release. Regular files can test byte validation, but they cannot stand in for the FIFO's blocking open, read, and EOF behavior.
