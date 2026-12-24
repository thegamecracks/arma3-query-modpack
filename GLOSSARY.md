# arma3-query-modpack

Domain language for the Arma 3 server modpacks this project queries.

## Language

**Creator DLC (CDLC)**: An official Arma 3 DLC created by a third-party studio
and published on Steam. _Avoid_: DLC, CDLC mod

**Mod**: A Steam Workshop item required by an Arma 3 server, identified by its
Steam ID and reported with a display name. _Avoid_: Addon, workshop mod

**Modpack**: The set of **Mods** and **Creator DLCs** required by an Arma 3
server. _Avoid_: Mod list, pack

**Steam ID**: An identifier reported for a **Mod** or **Creator DLC**: a
**Workshop ID** for a **Mod**, or an **App ID** for a **Creator DLC**. _Avoid_:
Published ID

**Workshop ID**: The Steam Workshop item ID that identifies a **Mod**. _Avoid_:
Mod ID, published ID

**App ID**: The Steam application ID that identifies a **Creator DLC**. _Avoid_:
DLC ID, published ID

**Undefined Steam ID**: A **Steam ID** reported as zero, meaning it identifies
neither a valid **Workshop ID** nor a valid **App ID**. _Avoid_: Null Steam ID,
missing Steam ID, null workshop ID, null mod ID
