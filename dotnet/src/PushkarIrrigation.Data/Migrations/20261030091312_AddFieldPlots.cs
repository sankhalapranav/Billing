using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace PushkarIrrigation.Data.Migrations
{
    /// <inheritdoc />
    public partial class AddFieldPlots : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "FieldPlots",
                columns: table => new
                {
                    Id = table.Column<int>(type: "INTEGER", nullable: false)
                        .Annotation("Sqlite:Autoincrement", true),
                    SchemeFileId = table.Column<int>(type: "INTEGER", nullable: false),
                    PlotNumber = table.Column<int>(type: "INTEGER", nullable: false),
                    GroupNo = table.Column<string>(type: "TEXT", nullable: true),
                    CropId = table.Column<int>(type: "INTEGER", nullable: true),
                    IrrigationType = table.Column<string>(type: "TEXT", nullable: false),
                    DrippersPerPlant = table.Column<int>(type: "INTEGER", nullable: false),
                    ScaleCmPerM = table.Column<double>(type: "REAL", nullable: false),
                    LateralDirection = table.Column<string>(type: "TEXT", nullable: false),
                    RowSpacingM = table.Column<double>(type: "REAL", nullable: true),
                    PlantSpacingM = table.Column<double>(type: "REAL", nullable: true),
                    LengthM = table.Column<double>(type: "REAL", nullable: true),
                    WidthM = table.Column<double>(type: "REAL", nullable: true),
                    RotationDeg = table.Column<int>(type: "INTEGER", nullable: false),
                    IsLocked = table.Column<bool>(type: "INTEGER", nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "TEXT", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "TEXT", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_FieldPlots", x => x.Id);
                    table.ForeignKey(
                        name: "FK_FieldPlots_SchemeFiles_SchemeFileId",
                        column: x => x.SchemeFileId,
                        principalTable: "SchemeFiles",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "FieldPlotElements",
                columns: table => new
                {
                    Id = table.Column<int>(type: "INTEGER", nullable: false)
                        .Annotation("Sqlite:Autoincrement", true),
                    FieldPlotId = table.Column<int>(type: "INTEGER", nullable: false),
                    ElementType = table.Column<string>(type: "TEXT", nullable: false),
                    X = table.Column<double>(type: "REAL", nullable: false),
                    Y = table.Column<double>(type: "REAL", nullable: false),
                    X2 = table.Column<double>(type: "REAL", nullable: true),
                    Y2 = table.Column<double>(type: "REAL", nullable: true),
                    SortOrder = table.Column<int>(type: "INTEGER", nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "TEXT", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "TEXT", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_FieldPlotElements", x => x.Id);
                    table.ForeignKey(
                        name: "FK_FieldPlotElements_FieldPlots_FieldPlotId",
                        column: x => x.FieldPlotId,
                        principalTable: "FieldPlots",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateIndex(
                name: "IX_FieldPlotElements_FieldPlotId",
                table: "FieldPlotElements",
                column: "FieldPlotId");

            migrationBuilder.CreateIndex(
                name: "IX_FieldPlots_SchemeFileId",
                table: "FieldPlots",
                column: "SchemeFileId");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "FieldPlotElements");

            migrationBuilder.DropTable(
                name: "FieldPlots");
        }
    }
}
