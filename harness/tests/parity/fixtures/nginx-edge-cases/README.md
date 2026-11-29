# Nginx parser edge-case corpus

These files are parser inputs, not expected-safe configurations. They are designed to expose unsafe assumptions in regex-only extraction. A future parser test must assert tokenization and effective directive/location semantics, not merely whether a regex finds a directive.

Cases:
- `01_nested_blocks.conf`: nested server/location/if structure and brace counting.
- `02_quoted_delimiters.conf`: braces, semicolons, and hash characters inside quoted values.
- `03_comments_and_hashes.conf`: comments versus literal hashes in quoted strings and URLs.
- `04_include_order.conf`: include expansion and later override ordering.
- `05_location_precedence.conf`: exact, prefix, `^~`, case-insensitive regex, and regex ordering.
- `06_inheritance.conf`: http/server/location inheritance and duplicate directives.
- `07_malformed.conf`: unmatched braces and unterminated quoted string; parser must reject, not guess.
- `08_equivalent_formatting.conf`: same semantics with different whitespace/comments.

No fixture claims a real nginx daemon accepts the file. Syntax validation and effective-config expansion must be separate assertions.
