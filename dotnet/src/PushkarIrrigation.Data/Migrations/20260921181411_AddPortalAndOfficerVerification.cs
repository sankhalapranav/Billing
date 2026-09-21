using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace PushkarIrrigation.Data.Migrations
{
    /// <inheritdoc />
    public partial class AddPortalAndOfficerVerification : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AddColumn<string>(
                name: "OfficerName",
                table: "SchemeFiles",
                type: "TEXT",
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "OfficerVerificationDate",
                table: "SchemeFiles",
                type: "TEXT",
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "PortalApplicationNumber",
                table: "SchemeFiles",
                type: "TEXT",
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "PortalUploadDate",
                table: "SchemeFiles",
                type: "TEXT",
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "VerificationRemarks",
                table: "SchemeFiles",
                type: "TEXT",
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "VerificationStatus",
                table: "SchemeFiles",
                type: "TEXT",
                nullable: true);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropColumn(
                name: "OfficerName",
                table: "SchemeFiles");

            migrationBuilder.DropColumn(
                name: "OfficerVerificationDate",
                table: "SchemeFiles");

            migrationBuilder.DropColumn(
                name: "PortalApplicationNumber",
                table: "SchemeFiles");

            migrationBuilder.DropColumn(
                name: "PortalUploadDate",
                table: "SchemeFiles");

            migrationBuilder.DropColumn(
                name: "VerificationRemarks",
                table: "SchemeFiles");

            migrationBuilder.DropColumn(
                name: "VerificationStatus",
                table: "SchemeFiles");
        }
    }
}
