# Security scope

Context Pack reads local source files and writes indexes or context exports. It never calls a model or sends files over the network. Its runtime uses the Python standard library.

The tool rejects malformed JSON indexes, absolute/traversal paths, duplicate identifiers, invalid line ranges, and unsupported control characters. Indexing opens source components relative to a held root descriptor with `O_NOFOLLOW`, limits bytes and chunks, skips symlinks, and refuses unsupported platforms. Outputs are created with restrictive file permissions and are not overwritten without an explicit flag.

These controls do not provide secret detection, encrypted storage, a consistent snapshot of a changing folder, provenance verification, or protection against a compromised operating system or another process with your account's permissions. Hard-linked files are normal regular files within the chosen root. Do not index untrusted changing directory trees or assume filenames reveal whether content is sensitive.

Source instructions remain untrusted data. Markdown and JSON encoding prevent source text from becoming program code inside this application; they cannot guarantee that an AI model receiving an exported pack will ignore malicious instructions. Review a pack before sharing it.

For a vulnerability report, use the repository's private security reporting feature if it is enabled. Otherwise open an issue describing the affected component without credentials, private source excerpts, or a weaponized payload, and ask for a private reporting channel.
