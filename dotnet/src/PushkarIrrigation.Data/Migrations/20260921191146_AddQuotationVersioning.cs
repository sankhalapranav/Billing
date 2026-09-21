using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace PushkarIrrigation.Data.Migrations
{
    /// <inheritdoc />
    public partial class AddQuotationVersioning : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AddColumn<bool>(
                name: "IsLocked",
                table: "Quotations",
                type: "INTEGER",
                nullable: false,
                defaultValue: false);

            migrationBuilder.AddColumn<int>(
                name: "RootQuotationId",
                table: "Quotations",
                type: "INTEGER",
                nullable: true);

            migrationBuilder.AddColumn<int>(
                name: "SupersededByQuotationId",
                table: "Quotations",
                type: "INTEGER",
                nullable: true);

            migrationBuilder.AddColumn<int>(
                name: "VersionNumber",
                table: "Quotations",
                type: "INTEGER",
                nullable: false,
                defaultValue: 0);

            migrationBuilder.CreateIndex(
                name: "IX_Quotations_RootQuotationId",
                table: "Quotations",
                column: "RootQuotationId");

            migrationBuilder.CreateIndex(
                name: "IX_Quotations_SupersededByQuotationId",
                table: "Quotations",
                column: "SupersededByQuotationId");

            migrationBuilder.AddForeignKey(
                name: "FK_Quotations_Quotations_RootQuotationId",
                table: "Quotations",
                column: "RootQuotationId",
                principalTable: "Quotations",
                principalColumn: "Id",
                onDelete: ReferentialAction.Restrict);

            migrationBuilder.AddForeignKey(
                name: "FK_Quotations_Quotations_SupersededByQuotationId",
                table: "Quotations",
                column: "SupersededByQuotationId",
                principalTable: "Quotations",
                principalColumn: "Id",
                onDelete: ReferentialAction.Restrict);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropForeignKey(
                name: "FK_Quotations_Quotations_RootQuotationId",
                table: "Quotations");

            migrationBuilder.DropForeignKey(
                name: "FK_Quotations_Quotations_SupersededByQuotationId",
                table: "Quotations");

            migrationBuilder.DropIndex(
                name: "IX_Quotations_RootQuotationId",
                table: "Quotations");

            migrationBuilder.DropIndex(
                name: "IX_Quotations_SupersededByQuotationId",
                table: "Quotations");

            migrationBuilder.DropColumn(
                name: "IsLocked",
                table: "Quotations");

            migrationBuilder.DropColumn(
                name: "RootQuotationId",
                table: "Quotations");

            migrationBuilder.DropColumn(
                name: "SupersededByQuotationId",
                table: "Quotations");

            migrationBuilder.DropColumn(
                name: "VersionNumber",
                table: "Quotations");
        }
    }
}
