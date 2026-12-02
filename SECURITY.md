# Security Policy

## 🛡️ Supported Versions

Only the latest release of Minecraft Portable receives security fixes. Please update to it before reporting a problem.

| Version | Supported |
|---------|-----------|
| Latest release | ✅ |
| Older releases | ❌ |

## 📣 Reporting a Vulnerability

**Please do not report security problems in public issues, discussions or pull requests.**

Report them privately through GitHub instead:

1. Go to the [Security tab](https://github.com/hemiipatu/MinecraftPortable/security) of this repository
2. Choose **Report a vulnerability** ([direct link](https://github.com/hemiipatu/MinecraftPortable/security/advisories/new))
3. Describe the problem, the affected version, and the steps to reproduce it

Only the maintainer can see the report. You will get a reply as soon as possible, and you will be kept informed while a fix is prepared. Once a fix is released, the advisory is published and you are credited unless you ask not to be.

## 🔒 Scope

Please report anything that lets someone:
- Make a launcher script download or run something other than the official Minecraft Launcher or Adoptium Java
- Run code through the launcher scripts, their arguments or the files they create
- Write outside the portable folder

Not in scope: problems in Minecraft, the Minecraft Launcher or Java themselves (report those to Mojang or Adoptium).
