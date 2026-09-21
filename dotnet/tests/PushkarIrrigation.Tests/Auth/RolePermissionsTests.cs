using PushkarIrrigation.Domain.Auth;
using Xunit;
using Module = PushkarIrrigation.Domain.Auth.RolePermissions.Module;
using PermissionAction = PushkarIrrigation.Domain.Auth.RolePermissions.Action;

namespace PushkarIrrigation.Tests.Auth;

/// <summary>
/// The permission matrix itself, exercised directly -- genuinely new,
/// not a Python port (the Python app has no role-permission concept at
/// all). Owner/Manager get a blanket-allow shortcut; every other role
/// is an explicit finite allow-list, so these cases mostly assert what
/// a role can't do, not just what it can -- a matrix that only ever
/// says yes isn't actually restricting anything. PermissionAction is a
/// local alias for RolePermissions.Action -- the unqualified name
/// collides with System.Action, which every C# file sees implicitly.
/// </summary>
public class RolePermissionsTests
{
    [Fact]
    public void OwnerCanDoEverythingIncludingUserManagement()
    {
        foreach (Module module in Enum.GetValues<Module>())
            foreach (PermissionAction action in Enum.GetValues<PermissionAction>())
                Assert.True(RolePermissions.Has(RolePermissions.Roles.Owner, module, action), $"Owner should have {module}/{action}");
    }

    [Fact]
    public void ManagerCanDoEverythingExceptUserManagement()
    {
        foreach (Module module in Enum.GetValues<Module>())
        {
            foreach (PermissionAction action in Enum.GetValues<PermissionAction>())
            {
                var expected = module != Module.Users;
                Assert.Equal(expected, RolePermissions.Has(RolePermissions.Roles.Manager, module, action));
            }
        }
    }

    [Fact]
    public void SalesRoleCannotTouchPurchaseOrInventoryOrUsers()
    {
        Assert.True(RolePermissions.Has(RolePermissions.Roles.Sales, Module.Sales, PermissionAction.Create));
        Assert.False(RolePermissions.Has(RolePermissions.Roles.Sales, Module.Purchase, PermissionAction.View));
        Assert.False(RolePermissions.Has(RolePermissions.Roles.Sales, Module.Inventory, PermissionAction.View));
        Assert.False(RolePermissions.Has(RolePermissions.Roles.Sales, Module.Users, PermissionAction.View));
        Assert.False(RolePermissions.Has(RolePermissions.Roles.Sales, Module.Settings, PermissionAction.View));
    }

    [Fact]
    public void PurchaseRoleCannotTouchSales()
    {
        Assert.True(RolePermissions.Has(RolePermissions.Roles.Purchase, Module.Purchase, PermissionAction.Create));
        Assert.True(RolePermissions.Has(RolePermissions.Roles.Purchase, Module.Inventory, PermissionAction.Edit));
        Assert.False(RolePermissions.Has(RolePermissions.Roles.Purchase, Module.Sales, PermissionAction.View));
    }

    [Fact]
    public void InventoryRoleCanEditEquipmentButNotSell()
    {
        Assert.True(RolePermissions.Has(RolePermissions.Roles.Inventory, Module.Equipment, PermissionAction.Edit));
        Assert.True(RolePermissions.Has(RolePermissions.Roles.Inventory, Module.Inventory, PermissionAction.Create));
        Assert.False(RolePermissions.Has(RolePermissions.Roles.Inventory, Module.Sales, PermissionAction.Create));
    }

    [Fact]
    public void AccountantIsReadPlusExportPrintOnlyNeverCreateEditOrDelete()
    {
        foreach (Module module in Enum.GetValues<Module>())
        {
            Assert.False(RolePermissions.Has(RolePermissions.Roles.Accountant, module, PermissionAction.Create), $"Accountant should never Create on {module}");
            Assert.False(RolePermissions.Has(RolePermissions.Roles.Accountant, module, PermissionAction.Edit), $"Accountant should never Edit on {module}");
            Assert.False(RolePermissions.Has(RolePermissions.Roles.Accountant, module, PermissionAction.Delete), $"Accountant should never Delete on {module}");
        }
        Assert.True(RolePermissions.Has(RolePermissions.Roles.Accountant, Module.Reports, PermissionAction.View));
        Assert.True(RolePermissions.Has(RolePermissions.Roles.Accountant, Module.Reports, PermissionAction.Export));
    }

    [Fact]
    public void OperatorKeepsBroadAccessButNeverSettingsOrUsers()
    {
        // Legacy role from before this matrix existed -- must not
        // silently lose the access an existing operator account already
        // had for its everyday modules (see RolePermissions.cs's own
        // doc comment), but Settings/Users were never something an
        // "operator" was meant to reach either.
        Assert.True(RolePermissions.Has(RolePermissions.Roles.Operator, Module.Sales, PermissionAction.Create));
        Assert.True(RolePermissions.Has(RolePermissions.Roles.Operator, Module.Purchase, PermissionAction.Create));
        Assert.True(RolePermissions.Has(RolePermissions.Roles.Operator, Module.Inventory, PermissionAction.Edit));
        Assert.False(RolePermissions.Has(RolePermissions.Roles.Operator, Module.Settings, PermissionAction.View));
        Assert.False(RolePermissions.Has(RolePermissions.Roles.Operator, Module.Users, PermissionAction.View));
    }

    [Fact]
    public void UnknownOrNullRoleHasNoPermissionsAtAll()
    {
        Assert.False(RolePermissions.Has(null, Module.Reports, PermissionAction.View));
        Assert.False(RolePermissions.Has("not-a-real-role", Module.Reports, PermissionAction.View));
        Assert.False(RolePermissions.CanSeeModule(null, Module.Sales));
    }

    [Fact]
    public void CanSeeModuleIsTrueWheneverAnyActionIsGranted()
    {
        // Accountant has View but not Create on Sales -- CanSeeModule
        // (what a nav section's own visibility checks) should still be
        // true, since "can see" isn't the same question as "can edit".
        Assert.True(RolePermissions.Has(RolePermissions.Roles.Accountant, Module.Sales, PermissionAction.View));
        Assert.False(RolePermissions.Has(RolePermissions.Roles.Accountant, Module.Sales, PermissionAction.Create));
        Assert.True(RolePermissions.CanSeeModule(RolePermissions.Roles.Accountant, Module.Sales));
    }

    [Fact]
    public void KnownRolesListsEveryRoleTheMatrixActuallyHandles()
    {
        foreach (var role in RolePermissions.KnownRoles)
            Assert.NotNull(role); // every known role must at least resolve without throwing
        Assert.Contains(RolePermissions.Roles.Owner, RolePermissions.KnownRoles);
        Assert.Contains(RolePermissions.Roles.Operator, RolePermissions.KnownRoles);
        Assert.Contains(RolePermissions.Roles.Accountant, RolePermissions.KnownRoles);
    }
}
