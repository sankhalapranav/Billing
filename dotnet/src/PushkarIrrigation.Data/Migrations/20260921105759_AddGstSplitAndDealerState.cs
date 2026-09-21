using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace PushkarIrrigation.Data.Migrations
{
    /// <inheritdoc />
    public partial class AddGstSplitAndDealerState : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AddColumn<string>(
                name: "State",
                table: "Settings",
                type: "TEXT",
                nullable: true);

            migrationBuilder.AddColumn<long>(
                name: "CgstPaise",
                table: "PurchaseItems",
                type: "INTEGER",
                nullable: false,
                defaultValue: 0L);

            migrationBuilder.AddColumn<long>(
                name: "IgstPaise",
                table: "PurchaseItems",
                type: "INTEGER",
                nullable: false,
                defaultValue: 0L);

            migrationBuilder.AddColumn<long>(
                name: "SgstPaise",
                table: "PurchaseItems",
                type: "INTEGER",
                nullable: false,
                defaultValue: 0L);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropColumn(
                name: "State",
                table: "Settings");

            migrationBuilder.DropColumn(
                name: "CgstPaise",
                table: "PurchaseItems");

            migrationBuilder.DropColumn(
                name: "IgstPaise",
                table: "PurchaseItems");

            migrationBuilder.DropColumn(
                name: "SgstPaise",
                table: "PurchaseItems");
        }
    }
}
