using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace PushkarIrrigation.Data.Migrations
{
    /// <inheritdoc />
    public partial class AddCompanyGovernanceAndProductCompany : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AddColumn<int>(
                name: "ManufacturingCompanyId",
                table: "Products",
                type: "INTEGER",
                nullable: true);

            migrationBuilder.AddColumn<bool>(
                name: "IsActive",
                table: "ManufacturingCompanies",
                type: "INTEGER",
                nullable: false,
                defaultValue: false);

            migrationBuilder.AddColumn<bool>(
                name: "IsDripCompany",
                table: "ManufacturingCompanies",
                type: "INTEGER",
                nullable: false,
                defaultValue: false);

            migrationBuilder.CreateIndex(
                name: "IX_Products_ManufacturingCompanyId",
                table: "Products",
                column: "ManufacturingCompanyId");

            migrationBuilder.AddForeignKey(
                name: "FK_Products_ManufacturingCompanies_ManufacturingCompanyId",
                table: "Products",
                column: "ManufacturingCompanyId",
                principalTable: "ManufacturingCompanies",
                principalColumn: "Id",
                onDelete: ReferentialAction.Restrict);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropForeignKey(
                name: "FK_Products_ManufacturingCompanies_ManufacturingCompanyId",
                table: "Products");

            migrationBuilder.DropIndex(
                name: "IX_Products_ManufacturingCompanyId",
                table: "Products");

            migrationBuilder.DropColumn(
                name: "ManufacturingCompanyId",
                table: "Products");

            migrationBuilder.DropColumn(
                name: "IsActive",
                table: "ManufacturingCompanies");

            migrationBuilder.DropColumn(
                name: "IsDripCompany",
                table: "ManufacturingCompanies");
        }
    }
}
