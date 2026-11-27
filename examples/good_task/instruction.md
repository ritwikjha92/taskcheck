# Count distinct error codes

The log file `/app/server.log` contains one event per line in the form
`<timestamp> <LEVEL> code=<NNN> <message>`. Write a script `/app/count.sh` that
reads the log and writes to `/app/result.txt` one line per distinct error code
(lines whose level is `ERROR`), formatted as `<code> <count>`, sorted by count
descending and then by code ascending. Lines at other levels must be ignored.
Malformed lines (no `code=` field) must be skipped without failing the script.
