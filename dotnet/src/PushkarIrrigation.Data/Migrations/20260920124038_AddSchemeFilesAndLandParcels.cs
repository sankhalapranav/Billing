using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace PushkarIrrigation.Data.Migrations
{
    /// <inheritdoc />
    public partial class AddSchemeFilesAndLandParcels : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "LandParcels",
                columns: table => new
                {
                    Id = table.Column<int>(type: "INTEGER", nullable: false)
                        .Annotation("Sqlite:Autoincrement", true),
                    FarmerId = table.Column<int>(type: "INTEGER", nullable: false),
                    DistrictId = table.Column<int>(type: "INTEGER", nullable: true),
                    TalukaId = table.Column<int>(type: "INTEGER", nullable: true),
                    VillageId = table.Column<int>(type: "INTEGER", nullable: true),
                    SurveyGatNo = table.Column<string>(type: "TEXT", nullable: true),
                    Subdivision = table.Column<string>(type: "TEXT", nullable: true),
                    Area712Ha = table.Column<double>(type: "REAL", nullable: true),
                    AreaMapHa = table.Column<double>(type: "REAL", nullable: true),
                    JointHolding = table.Column<bool>(type: "INTEGER", nullable: false),
                    SevenTwelvePdfPath = table.Column<string>(type: "TEXT", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "TEXT", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "TEXT", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_LandParcels", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "Schemes",
                columns: table => new
                {
                    Id = table.Column<int>(type: "INTEGER", nullable: false)
                        .Annotation("Sqlite:Autoincrement", true),
                    Code = table.Column<string>(type: "TEXT", nullable: false),
                    NameEn = table.Column<string>(type: "TEXT", nullable: false),
                    NameMr = table.Column<string>(type: "TEXT", nullable: false),
                    DescriptionEn = table.Column<string>(type: "TEXT", nullable: true),
                    DescriptionMr = table.Column<string>(type: "TEXT", nullable: true),
                    AuthorityNote = table.Column<string>(type: "TEXT", nullable: true),
                    ReferenceUrl = table.Column<string>(type: "TEXT", nullable: true),
                    IsBuilt = table.Column<bool>(type: "INTEGER", nullable: false),
                    IsActive = table.Column<bool>(type: "INTEGER", nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "TEXT", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "TEXT", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_Schemes", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "LandParcelCorners",
                columns: table => new
                {
                    Id = table.Column<int>(type: "INTEGER", nullable: false)
                        .Annotation("Sqlite:Autoincrement", true),
                    LandParcelId = table.Column<int>(type: "INTEGER", nullable: false),
                    Corner = table.Column<string>(type: "TEXT", nullable: false),
                    Latitude = table.Column<double>(type: "REAL", nullable: false),
                    Longitude = table.Column<double>(type: "REAL", nullable: false),
                    Sequence = table.Column<int>(type: "INTEGER", nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "TEXT", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "TEXT", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_LandParcelCorners", x => x.Id);
                    table.ForeignKey(
                        name: "FK_LandParcelCorners_LandParcels_LandParcelId",
                        column: x => x.LandParcelId,
                        principalTable: "LandParcels",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "SchemeSettings",
                columns: table => new
                {
                    Id = table.Column<int>(type: "INTEGER", nullable: false)
                        .Annotation("Sqlite:Autoincrement", true),
                    SchemeId = table.Column<int>(type: "INTEGER", nullable: false),
                    HsnNo = table.Column<string>(type: "TEXT", nullable: true),
                    FinancialYear = table.Column<string>(type: "TEXT", nullable: false),
                    JurisdictionTown = table.Column<string>(type: "TEXT", nullable: true),
                    CgstPct = table.Column<double>(type: "REAL", nullable: false),
                    SgstPct = table.Column<double>(type: "REAL", nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "TEXT", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "TEXT", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_SchemeSettings", x => x.Id);
                    table.ForeignKey(
                        name: "FK_SchemeSettings_Schemes_SchemeId",
                        column: x => x.SchemeId,
                        principalTable: "Schemes",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateTable(
                name: "SchemeSubsidyRates",
                columns: table => new
                {
                    Id = table.Column<int>(type: "INTEGER", nullable: false)
                        .Annotation("Sqlite:Autoincrement", true),
                    SchemeId = table.Column<int>(type: "INTEGER", nullable: false),
                    RevisionLabel = table.Column<string>(type: "TEXT", nullable: false),
                    ScStPct = table.Column<double>(type: "REAL", nullable: false),
                    SmallFarmerPct = table.Column<double>(type: "REAL", nullable: false),
                    OtherPct = table.Column<double>(type: "REAL", nullable: false),
                    SmallFarmerThresholdHa = table.Column<double>(type: "REAL", nullable: false),
                    IsActive = table.Column<bool>(type: "INTEGER", nullable: false),
                    EffectiveFrom = table.Column<string>(type: "TEXT", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "TEXT", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "TEXT", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_SchemeSubsidyRates", x => x.Id);
                    table.ForeignKey(
                        name: "FK_SchemeSubsidyRates_Schemes_SchemeId",
                        column: x => x.SchemeId,
                        principalTable: "Schemes",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateTable(
                name: "SchemeFiles",
                columns: table => new
                {
                    Id = table.Column<int>(type: "INTEGER", nullable: false)
                        .Annotation("Sqlite:Autoincrement", true),
                    FarmerId = table.Column<int>(type: "INTEGER", nullable: false),
                    LandParcelId = table.Column<int>(type: "INTEGER", nullable: true),
                    SchemeId = table.Column<int>(type: "INTEGER", nullable: false),
                    FileNumber = table.Column<string>(type: "TEXT", nullable: false),
                    FinancialYear = table.Column<string>(type: "TEXT", nullable: false),
                    Status = table.Column<string>(type: "TEXT", nullable: false),
                    CropId = table.Column<int>(type: "INTEGER", nullable: true),
                    IrrigationAreaHa = table.Column<double>(type: "REAL", nullable: true),
                    RowSpacingM = table.Column<double>(type: "REAL", nullable: true),
                    PlantSpacingM = table.Column<double>(type: "REAL", nullable: true),
                    IrrigationSetType = table.Column<string>(type: "TEXT", nullable: true),
                    IrrigationSource = table.Column<string>(type: "TEXT", nullable: true),
                    PowerSource = table.Column<string>(type: "TEXT", nullable: true),
                    SoilType = table.Column<string>(type: "TEXT", nullable: true),
                    PumpCapacityHp = table.Column<double>(type: "REAL", nullable: true),
                    ManufacturingCompanyId = table.Column<int>(type: "INTEGER", nullable: true),
                    ApplicationDate = table.Column<string>(type: "TEXT", nullable: true),
                    PresanctionNumber = table.Column<string>(type: "TEXT", nullable: true),
                    PresanctionDate = table.Column<string>(type: "TEXT", nullable: true),
                    PresanctionRecordedByUserId = table.Column<int>(type: "INTEGER", nullable: true),
                    BillNumber = table.Column<string>(type: "TEXT", nullable: true),
                    BillDate = table.Column<string>(type: "TEXT", nullable: true),
                    CompletionDate = table.Column<string>(type: "TEXT", nullable: true),
                    Witness1Name = table.Column<string>(type: "TEXT", nullable: true),
                    Witness1Village = table.Column<string>(type: "TEXT", nullable: true),
                    Witness2Name = table.Column<string>(type: "TEXT", nullable: true),
                    Witness2Village = table.Column<string>(type: "TEXT", nullable: true),
                    SubsidyRateId = table.Column<int>(type: "INTEGER", nullable: true),
                    LastSavedAt = table.Column<string>(type: "TEXT", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "TEXT", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "TEXT", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_SchemeFiles", x => x.Id);
                    table.ForeignKey(
                        name: "FK_SchemeFiles_Crops_CropId",
                        column: x => x.CropId,
                        principalTable: "Crops",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_SchemeFiles_LandParcels_LandParcelId",
                        column: x => x.LandParcelId,
                        principalTable: "LandParcels",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_SchemeFiles_ManufacturingCompanies_ManufacturingCompanyId",
                        column: x => x.ManufacturingCompanyId,
                        principalTable: "ManufacturingCompanies",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_SchemeFiles_SchemeSubsidyRates_SubsidyRateId",
                        column: x => x.SubsidyRateId,
                        principalTable: "SchemeSubsidyRates",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_SchemeFiles_Schemes_SchemeId",
                        column: x => x.SchemeId,
                        principalTable: "Schemes",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateTable(
                name: "JointHolders",
                columns: table => new
                {
                    Id = table.Column<int>(type: "INTEGER", nullable: false)
                        .Annotation("Sqlite:Autoincrement", true),
                    SchemeFileId = table.Column<int>(type: "INTEGER", nullable: false),
                    Name = table.Column<string>(type: "TEXT", nullable: false),
                    ShareNote = table.Column<string>(type: "TEXT", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "TEXT", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "TEXT", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_JointHolders", x => x.Id);
                    table.ForeignKey(
                        name: "FK_JointHolders_SchemeFiles_SchemeFileId",
                        column: x => x.SchemeFileId,
                        principalTable: "SchemeFiles",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateIndex(
                name: "IX_JointHolders_SchemeFileId",
                table: "JointHolders",
                column: "SchemeFileId");

            migrationBuilder.CreateIndex(
                name: "IX_LandParcelCorners_LandParcelId",
                table: "LandParcelCorners",
                column: "LandParcelId");

            migrationBuilder.CreateIndex(
                name: "IX_SchemeFiles_CropId",
                table: "SchemeFiles",
                column: "CropId");

            migrationBuilder.CreateIndex(
                name: "IX_SchemeFiles_FileNumber",
                table: "SchemeFiles",
                column: "FileNumber",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_SchemeFiles_LandParcelId",
                table: "SchemeFiles",
                column: "LandParcelId");

            migrationBuilder.CreateIndex(
                name: "IX_SchemeFiles_ManufacturingCompanyId",
                table: "SchemeFiles",
                column: "ManufacturingCompanyId");

            migrationBuilder.CreateIndex(
                name: "IX_SchemeFiles_SchemeId",
                table: "SchemeFiles",
                column: "SchemeId");

            migrationBuilder.CreateIndex(
                name: "IX_SchemeFiles_SubsidyRateId",
                table: "SchemeFiles",
                column: "SubsidyRateId");

            migrationBuilder.CreateIndex(
                name: "IX_SchemeSettings_SchemeId",
                table: "SchemeSettings",
                column: "SchemeId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_SchemeSubsidyRates_SchemeId",
                table: "SchemeSubsidyRates",
                column: "SchemeId");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "JointHolders");

            migrationBuilder.DropTable(
                name: "LandParcelCorners");

            migrationBuilder.DropTable(
                name: "SchemeSettings");

            migrationBuilder.DropTable(
                name: "SchemeFiles");

            migrationBuilder.DropTable(
                name: "LandParcels");

            migrationBuilder.DropTable(
                name: "SchemeSubsidyRates");

            migrationBuilder.DropTable(
                name: "Schemes");
        }
    }
}
