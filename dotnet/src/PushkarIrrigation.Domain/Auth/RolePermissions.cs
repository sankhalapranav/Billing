namespace PushkarIrrigation.Domain.Auth;

/// <summary>
/// A real, centrally-defined permission matrix -- genuinely new, not a
/// Python port (the Python app, and this port until now, only ever
/// distinguished "owner" vs "operator"). <see cref="User.Role"/> keeps
/// storing a plain string so every existing seeded/created account
/// (all "owner" or "operator" today) stays valid with no data
/// migration -- "operator" is kept as its own recognised role here,
/// deliberately given broad day-to-day access (matching what an
/// "operator" account could already do everywhere in this app before
/// this matrix existed, since nothing previously checked module-level
/// permissions at all) rather than silently narrowing every existing
/// operator account's access the moment this ships.
/// </summary>
public static class RolePermissions
{
    public static class Roles
    {
        public const string Owner = "owner";
        public const string Manager = "manager";
        public const string Sales = "sales";
        public const string Purchase = "purchase";
        public const string Inventory = "inventory";
        public const string Accountant = "accountant";

        // Legacy role name from before this matrix existed (task #57) --
        // kept, not removed, so an existing dealer's database needs no
        // migration. See this class's own doc comment.
        public const string Operator = "operator";
    }

    public static readonly string[] KnownRoles =
    [
        Roles.Owner, Roles.Manager, Roles.Sales, Roles.Purchase,
        Roles.Inventory, Roles.Accountant, Roles.Operator,
    ];

    public enum Module
    {
        Sales, Purchase, Inventory, Farmers, Equipment, Reports, Masters, Settings, Users,
    }

    public enum Action
    {
        View, Create, Edit, Delete, Print, Export,
    }

    // The matrix itself. Owner and Manager get a blanket allow (Manager
    // minus Users, which stays owner-only -- creating/deactivating
    // accounts is an ownership decision, not a day-to-day management
    // one). Every other role is an explicit, finite allow-list -- no
    // role falls through to a default "allow" for a module/action pair
    // it isn't listed for.
    private static readonly Dictionary<string, (Module Module, Action Action)[]> Grants = new()
    {
        [Roles.Sales] =
        [
            (Module.Sales, Action.View), (Module.Sales, Action.Create), (Module.Sales, Action.Edit), (Module.Sales, Action.Print),
            (Module.Farmers, Action.View), (Module.Farmers, Action.Create), (Module.Farmers, Action.Edit),
            (Module.Masters, Action.View),
            (Module.Reports, Action.View), (Module.Reports, Action.Print),
        ],
        [Roles.Purchase] =
        [
            (Module.Purchase, Action.View), (Module.Purchase, Action.Create), (Module.Purchase, Action.Edit), (Module.Purchase, Action.Print),
            (Module.Inventory, Action.View), (Module.Inventory, Action.Create), (Module.Inventory, Action.Edit),
            (Module.Masters, Action.View),
            (Module.Reports, Action.View),
        ],
        [Roles.Inventory] =
        [
            (Module.Inventory, Action.View), (Module.Inventory, Action.Create), (Module.Inventory, Action.Edit),
            (Module.Equipment, Action.View), (Module.Equipment, Action.Create), (Module.Equipment, Action.Edit),
            (Module.Masters, Action.View),
            (Module.Reports, Action.View),
        ],
        [Roles.Accountant] =
        [
            // Read + export/print only, everywhere it makes sense --
            // never Create/Edit/Delete on any module.
            (Module.Sales, Action.View), (Module.Sales, Action.Print), (Module.Sales, Action.Export),
            (Module.Purchase, Action.View), (Module.Purchase, Action.Print), (Module.Purchase, Action.Export),
            (Module.Inventory, Action.View), (Module.Inventory, Action.Export),
            (Module.Farmers, Action.View),
            (Module.Masters, Action.View),
            (Module.Reports, Action.View), (Module.Reports, Action.Print), (Module.Reports, Action.Export),
        ],
        [Roles.Operator] =
        [
            // Broad day-to-day access, no Settings/Users -- see this
            // class's own doc comment on why this stays wide rather
            // than narrowed to match one of the new specific roles.
            (Module.Sales, Action.View), (Module.Sales, Action.Create), (Module.Sales, Action.Edit), (Module.Sales, Action.Print),
            (Module.Purchase, Action.View), (Module.Purchase, Action.Create), (Module.Purchase, Action.Edit), (Module.Purchase, Action.Print),
            (Module.Inventory, Action.View), (Module.Inventory, Action.Create), (Module.Inventory, Action.Edit),
            (Module.Equipment, Action.View), (Module.Equipment, Action.Create), (Module.Equipment, Action.Edit),
            (Module.Farmers, Action.View), (Module.Farmers, Action.Create), (Module.Farmers, Action.Edit),
            (Module.Masters, Action.View), (Module.Masters, Action.Edit),
            (Module.Reports, Action.View), (Module.Reports, Action.Print), (Module.Reports, Action.Export),
        ],
    };

    public static bool Has(string? role, Module module, Action action)
    {
        if (role is null) return false;
        if (role == Roles.Owner) return true;
        if (role == Roles.Manager) return module != Module.Users;
        return Grants.TryGetValue(role, out var grants) && Array.IndexOf(grants, (module, action)) >= 0;
    }

    /// <summary>True if the role can see the module at all (any
    /// permission on it) -- what a nav section's own visibility should
    /// check, rather than one specific action.</summary>
    public static bool CanSeeModule(string? role, Module module)
    {
        if (role is null) return false;
        if (role is Roles.Owner or Roles.Manager) return true;
        return Grants.TryGetValue(role, out var grants) && Array.Exists(grants, g => g.Module == module);
    }
}
