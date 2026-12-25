# arma3-query-modpack

Domain language for the Arma 3 server modpacks this project queries.

## Language

**Creator DLC (CDLC)**: An official Arma 3 DLC created by a third-party studio
and published on Steam. _Avoid_: DLC, CDLC mod

**Mod**: A Steam Workshop item that provides game content, identified by its
Workshop ID. A Modpack lists required Mods; a Mod library contains installed
Mods. _Avoid_: Addon, workshop mod

**Modpack**: The set of Mods and Creator DLCs required by an Arma 3 server.
_Avoid_: Mod list, pack

**Preset**: A launcher-specific file listing the Modpack entries that the
launcher can use. A Preset omits entries that the launcher cannot represent.
_Avoid_: Mod list, modpack file

**Mod library**: A local directory containing installed Mods and/or Creator DLCs
to filter against a server: either a Workshop content directory or an Arma 3
game root. _Avoid_: modlist, modpack, mod root

**Steam ID**: An identifier reported for a Mod or Creator DLC: a Workshop ID for
a Mod, or an App ID for a Creator DLC. _Avoid_: Published ID

**Workshop ID**: The Steam Workshop item ID that identifies a Mod. _Avoid_: Mod
ID, published ID

**App ID**: The Steam application ID that identifies a Creator DLC. _Avoid_: DLC
ID, published ID

**Undefined Steam ID**: A Steam ID reported as zero, meaning it identifies
neither a valid Workshop ID nor a valid App ID. _Avoid_: Null Steam ID, missing
Steam ID, null workshop ID, null mod ID

**Addon file**: A `.pbo` or `.ebo` file in a Mod or Creator DLC's top-level
`addons/` directory. _Avoid_: PBO when also referring to EBOs, addon

**Key name**: The filename stem of a public key (`.bikey`) file, or the key
portion of a signature filename (`<addon file>.<key name>.bisign`). _Avoid_:
bikey name, key ID

**Signature file**: A `.bisign` file adjacent to an Addon file, binding it to a
Key name. _Avoid_: bisign, signature when referring to the file

**Server signature**: An entry in `Arma3Rules.signatures`: a Key name loaded in
the server's `keys/` directory. _Avoid_: key, server key, bikey list

**Allowed Mod**: A Mod or Creator DLC in a Mod library whose every Addon file
has a Signature file and whose Signature files all reference Server signatures.
_Avoid_: valid mod, whitelisted mod

**Excluded Mod**: A Mod or Creator DLC in a Mod library that is not an Allowed
Mod. _Avoid_: invalid mod, disallowed mod

**Unverifiable Mod**: An Excluded Mod with no checkable signature files.
_Avoid_: unknown mod, missing mod
