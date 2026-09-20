using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace PushkarIrrigation.Data.Migrations
{
    /// <inheritdoc />
    public partial class AddDesignAndBoqItems : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "BoqItems",
                columns: table => new
                {
                    Id = table.Column<int>(type: "INTEGER", nullable: false)
                        .Annotation("Sqlite:Autoincrement", true),
                    SchemeFileId = table.Column<int>(type: "INTEGER", nullable: false),
                    DesignId = table.Column<int>(type: "INTEGER", nullable: true),
                    ProductId = table.Column<int>(type: "INTEGER", nullable: true),
                    Name = table.Column<string>(type: "TEXT", nullable: false),
                    BatchNo = table.Column<string>(type: "TEXT", nullable: true),
                    CmlNo = table.Column<string>(type: "TEXT", nullable: true),
                    SizeSpec = table.Column<string>(type: "TEXT", nullable: true),
                    Quantity = table.Column<double>(type: "REAL", nullable: false),
                    Unit = table.Column<string>(type: "TEXT", nullable: false),
                    GovtRatePaise = table.Column<long>(type: "INTEGER", nullable: true),
                    RatePaise = table.Column<long>(type: "INTEGER", nullable: false),
                    AmountPaise = table.Column<long>(type: "INTEGER", nullable: false),
                    Section = table.Column<string>(type: "TEXT", nullable: false),
                    SortOrder = table.Column<int>(type: "INTEGER", nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "TEXT", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "TEXT", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_BoqItems", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "Designs",
                columns: table => new
                {
                    Id = table.Column<int>(type: "INTEGER", nullable: false)
                        .Annotation("Sqlite:Autoincrement", true),
                    SchemeFileId = table.Column<int>(type: "INTEGER", nullable: false),
                    OrientationMode = table.Column<string>(type: "TEXT", nullable: false),
                    OrientationAngleDeg = table.Column<double>(type: "REAL", nullable: false),
                    WaterSourceType = table.Column<string>(type: "TEXT", nullable: false),
                    ScaleCmToM = table.Column<double>(type: "REAL", nullable: false),
                    SubmainCount = table.Column<int>(type: "INTEGER", nullable: false),
                    SubmainDirection = table.Column<string>(type: "TEXT", nullable: false),
                    LateralMaxLengthM = table.Column<double>(type: "REAL", nullable: false),
                    ControlValveCount = table.Column<int>(type: "INTEGER", nullable: false),
                    FlushValveCount = table.Column<int>(type: "INTEGER", nullable: false),
                    Status = table.Column<string>(type: "TEXT", nullable: false),
                    SuggestedLateralLengthM = table.Column<double>(type: "REAL", nullable: true),
                    EstimatedPlants = table.Column<int>(type: "INTEGER", nullable: true),
                    EstimatedDrippers = table.Column<int>(type: "INTEGER", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "TEXT", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "TEXT", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_Designs", x => x.Id);
                });

            migrationBuilder.CreateIndex(
                name: "IX_Designs_SchemeFileId",
                table: "Designs",
                column: "SchemeFileId",
                unique: true);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "BoqItems");

            migrationBuilder.DropTable(
                name: "Designs");
        }
    }
}
