using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace PushkarIrrigation.Data.Migrations
{
    /// <inheritdoc />
    public partial class AddWaterSourcePosition : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AddColumn<double>(
                name: "WaterSourceLatitude",
                table: "Designs",
                type: "REAL",
                nullable: true);

            migrationBuilder.AddColumn<double>(
                name: "WaterSourceLongitude",
                table: "Designs",
                type: "REAL",
                nullable: true);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropColumn(
                name: "WaterSourceLatitude",
                table: "Designs");

            migrationBuilder.DropColumn(
                name: "WaterSourceLongitude",
                table: "Designs");
        }
    }
}
