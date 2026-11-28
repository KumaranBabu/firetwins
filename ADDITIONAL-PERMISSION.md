# Additional permission for add-ons (GPL-3.0 section 7)

DRAFT - to be reviewed by counsel before the first public release.

FireTwins is licensed under the GNU General Public License, version 3 or later (see [LICENSE](LICENSE)).
As the copyright holder of the FireTwins core, FireTwins grants the following additional permission under section 7 of the GNU GPL version 3:

**Add-ons.** You may create and convey an *Add-on* under terms of your choice, including proprietary terms, provided that the Add-on
interacts with FireTwins only through its documented add-on interface: the classes in `pyfds.plugins` (in particular
`pyfds.plugins.addon`), the `pyfds.plugins` entry-point group, and the public `pyfds.api` and `pyfds.agent.registry` interfaces.
Your Add-on may be loaded into the same process as FireTwins.

This permission applies only to code copyrighted by FireTwins and to contributions made under the [CLA](CLA.md). It does **not**:

- change the licence of FireTwins itself, which stays GPL-3.0-or-later, or require that you receive any Add-on's source;
- grant any rights in third-party components that FireTwins uses or bundles (see [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md)).
  An Add-on must not import or link GPL-only or AGPL libraries (for example Gmsh) unless it complies with those licences;
- extend to modified versions of the FireTwins core itself: if you modify the core and convey it, the GPL applies to your modifications.

If you modify this Program, you may extend this additional permission to your version, or delete it.
