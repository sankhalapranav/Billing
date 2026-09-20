using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace PushkarIrrigation.Data.Migrations
{
    /// <inheritdoc />
    public partial class AddQuotationBankDetailsAndItemDiscount : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AddColumn<string>(
                name: "ApplicationId",
                table: "Quotations",
                type: "TEXT",
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "BankAccountNo",
                table: "Quotations",
                type: "TEXT",
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "BankBranch",
                table: "Quotations",
                type: "TEXT",
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "BankIfscCode",
                table: "Quotations",
                type: "TEXT",
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "BankName",
                table: "Quotations",
                type: "TEXT",
                nullable: true);

            migrationBuilder.AddColumn<double>(
                name: "DiscountPct",
                table: "QuotationItems",
                type: "REAL",
                nullable: false,
                defaultValue: 0.0);

            migrationBuilder.AddColumn<string>(
                name: "SizeSpec",
                table: "QuotationItems",
                type: "TEXT",
                nullable: true);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropColumn(
                name: "ApplicationId",
                table: "Quotations");

            migrationBuilder.DropColumn(
                name: "BankAccountNo",
                table: "Quotations");

            migrationBuilder.DropColumn(
                name: "BankBranch",
                table: "Quotations");

            migrationBuilder.DropColumn(
                name: "BankIfscCode",
                table: "Quotations");

            migrationBuilder.DropColumn(
                name: "BankName",
                table: "Quotations");

            migrationBuilder.DropColumn(
                name: "DiscountPct",
                table: "QuotationItems");

            migrationBuilder.DropColumn(
                name: "SizeSpec",
                table: "QuotationItems");
        }
    }
}
