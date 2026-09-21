using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace PushkarIrrigation.Data.Migrations
{
    /// <inheritdoc />
    public partial class AddProjects : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AddColumn<int>(
                name: "ProjectId",
                table: "SchemeFiles",
                type: "INTEGER",
                nullable: true);

            migrationBuilder.AddColumn<int>(
                name: "ProjectId",
                table: "Quotations",
                type: "INTEGER",
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "Shivar",
                table: "LandParcels",
                type: "TEXT",
                nullable: true);

            migrationBuilder.CreateTable(
                name: "Projects",
                columns: table => new
                {
                    Id = table.Column<int>(type: "INTEGER", nullable: false)
                        .Annotation("Sqlite:Autoincrement", true),
                    FarmerId = table.Column<int>(type: "INTEGER", nullable: false),
                    LandParcelId = table.Column<int>(type: "INTEGER", nullable: false),
                    Name = table.Column<string>(type: "TEXT", nullable: false),
                    CropId = table.Column<int>(type: "INTEGER", nullable: true),
                    FinancialYear = table.Column<string>(type: "TEXT", nullable: false),
                    Status = table.Column<string>(type: "TEXT", nullable: false),
                    Note = table.Column<string>(type: "TEXT", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "TEXT", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "TEXT", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_Projects", x => x.Id);
                    table.ForeignKey(
                        name: "FK_Projects_LandParcels_LandParcelId",
                        column: x => x.LandParcelId,
                        principalTable: "LandParcels",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateIndex(
                name: "IX_SchemeFiles_ProjectId",
                table: "SchemeFiles",
                column: "ProjectId");

            migrationBuilder.CreateIndex(
                name: "IX_Quotations_ProjectId",
                table: "Quotations",
                column: "ProjectId");

            migrationBuilder.CreateIndex(
                name: "IX_Projects_LandParcelId",
                table: "Projects",
                column: "LandParcelId");

            migrationBuilder.AddForeignKey(
                name: "FK_Quotations_Projects_ProjectId",
                table: "Quotations",
                column: "ProjectId",
                principalTable: "Projects",
                principalColumn: "Id",
                onDelete: ReferentialAction.Restrict);

            migrationBuilder.AddForeignKey(
                name: "FK_SchemeFiles_Projects_ProjectId",
                table: "SchemeFiles",
                column: "ProjectId",
                principalTable: "Projects",
                principalColumn: "Id",
                onDelete: ReferentialAction.Restrict);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropForeignKey(
                name: "FK_Quotations_Projects_ProjectId",
                table: "Quotations");

            migrationBuilder.DropForeignKey(
                name: "FK_SchemeFiles_Projects_ProjectId",
                table: "SchemeFiles");

            migrationBuilder.DropTable(
                name: "Projects");

            migrationBuilder.DropIndex(
                name: "IX_SchemeFiles_ProjectId",
                table: "SchemeFiles");

            migrationBuilder.DropIndex(
                name: "IX_Quotations_ProjectId",
                table: "Quotations");

            migrationBuilder.DropColumn(
                name: "ProjectId",
                table: "SchemeFiles");

            migrationBuilder.DropColumn(
                name: "ProjectId",
                table: "Quotations");

            migrationBuilder.DropColumn(
                name: "Shivar",
                table: "LandParcels");
        }
    }
}
