using System.Net.Http.Json;
using PushkarIrrigation.Api.Dtos;
using PushkarIrrigation.Data;
using PushkarIrrigation.Domain.Billing;
using Xunit;

namespace PushkarIrrigation.Tests.Api;

/// <summary>
/// End-to-end coverage of the new SalesLedger (Sales Register/Stock
/// Book) -- the port PORT_STATUS.md's SchemeFile section flagged as
/// blocked until a Quotation actually carries a SchemeFileId through
/// to its Invoice. Exercises the real join path (Invoice.SchemeFileId
/// -> SchemeFile.ManufacturingCompanyId), not just the arithmetic in
/// isolation, since that join is the whole point of this port.
///
/// Invoice.Date is always "today" (ConvertToInvoice stamps
/// DateTime.UtcNow, not the quotation's own Date) -- unlike
/// PurchasesControllerTests' fixed far-future FY, these tests use
/// FinancialYear.Current() so the invoice actually lands inside the
/// register's own date-range filter.
/// </summary>
public class SalesAndStockControllerTests : IDisposable
{
    private readonly TestApiFactory _factory = new();
    private readonly HttpClient _client;

    public SalesAndStockControllerTests()
    {
        _client = _factory.CreateClient();
    }

    public void Dispose() => _factory.Dispose();

    private static readonly string Fy = FinancialYear.Current();

    private async Task<int> CreateFarmerAsync(string name) =>
        (await (await _client.PostAsJsonAsync("/api/farmers", new FarmerIn(name, null, null, null, null)))
            .Content.ReadFromJsonAsync<FarmerOut>())!.Id;

    private async Task<int> CreateCompanyAsync(string name) =>
        (await (await _client.PostAsJsonAsync(
            "/api/manufacturing-companies",
            new ManufacturingCompanyIn(name, null, null, null, null, null, null, null, null, null, null)
        )).Content.ReadFromJsonAsync<ManufacturingCompanyOut>())!.Id;

    private async Task<int> CreatePocraSchemeFileAsync(int farmerId, int companyId)
    {
        var schemes = (await _client.GetFromJsonAsync<List<SchemeOut>>("/api/schemes"))!;
        var schemeId = schemes.Single(s => s.Code == "POCRA").Id;
        var response = await _client.PostAsJsonAsync("/api/scheme-files",
            new SchemeFileIn(farmerId, schemeId, ManufacturingCompanyId: companyId));
        var schemeFileId = (await response.Content.ReadFromJsonAsync<SchemeFileOut>())!.Id;

        // Wave 96 (Wave H) gates Convert to Invoice on PR/Sanction for any
        // scheme-linked quotation -- record one so CreateInvoiceAsync below
        // keeps working, same as a real case would by the time it bills.
        using var presanctionContent = new MultipartFormDataContent
        {
            { new StringContent("PS-SALES-TEST"), "presanctionNumber" },
            { new StringContent("2026-01-01"), "presanctionDate" },
        };
        await _client.PostAsync($"/api/scheme-files/{schemeFileId}/presanction", presanctionContent);

        return schemeFileId;
    }

    private async Task<int> FindPvcPipeProductIdAsync()
    {
        var categories = (await _client.GetFromJsonAsync<List<ProductCategoryOut>>("/api/products/categories"))!;
        var pipeCategory = categories.Single(c => c.ComponentCategory == "pvc_pipe");
        return pipeCategory.Products.First().Id;
    }

    /// <summary>Creates a quotation against the given SchemeFile with one
    /// item on the given product, converts it to an invoice, and returns
    /// the invoice.</summary>
    private async Task<InvoiceOut> CreateInvoiceAsync(int farmerId, int schemeFileId, int productId, double quantity, long ratePaise)
    {
        var quotationPayload = new QuotationIn(
            SchemeFileId: schemeFileId, SchemeId: null, FarmerId: farmerId, Date: DateTime.UtcNow.ToString("yyyy-MM-dd"),
            CropId: null, SpacingLabel: null, IrrigationSetType: null, AreaHa: null,
            CgstPct: 0, SgstPct: 0, SubsidyPct: 0, FileExpensePaise: 0, AmountDepositedPaise: 0,
            Items: [new QuotationItemIn(productId, "PVC pipe", quantity, "m", ratePaise)]
        );
        var quotation = (await (await _client.PostAsJsonAsync("/api/quotations", quotationPayload))
            .Content.ReadFromJsonAsync<QuotationOut>())!;

        var response = await _client.PostAsync($"/api/quotations/{quotation.Id}/convert-to-invoice", null);
        response.EnsureSuccessStatusCode();
        return (await response.Content.ReadFromJsonAsync<InvoiceOut>())!;
    }

    [Fact]
    public async Task SalesRegisterAttributesAnInvoiceToItsSchemeFilesCompany()
    {
        var farmerId = await CreateFarmerAsync("Sales Register Test Farmer");
        var companyId = await CreateCompanyAsync("Sales Register Test Co A");
        var otherCompanyId = await CreateCompanyAsync("Sales Register Test Co B");
        var schemeFileId = await CreatePocraSchemeFileAsync(farmerId, companyId);
        var productId = await FindPvcPipeProductIdAsync();

        var invoice = await CreateInvoiceAsync(farmerId, schemeFileId, productId, 25, 10000);

        var reg = await _client.GetFromJsonAsync<SalesLedger.SalesRegisterResult>(
            $"/api/sales/annexure-d?companyId={companyId}&financialYear={Fy}");
        Assert.Equal(25, reg!.GrandTotalQty["pvc_pipe"]);
        Assert.Equal(invoice.TotalPaise, reg.GrandTotalAmountPaise);

        var thisMonth = reg.Months.Single(m => m.Month == DateTime.UtcNow.Month);
        Assert.False(thisMonth.IsNil);
        Assert.Single(thisMonth.Rows);
        Assert.Equal("Sales Register Test Farmer", thisMonth.Rows[0].FarmerName);
        Assert.Equal("Nanaji Deshmukh Krishi Sanjivani Prakalp", thisMonth.Rows[0].SchemeNameEn);

        // Scoped to a different company -> the invoice doesn't appear.
        var otherReg = await _client.GetFromJsonAsync<SalesLedger.SalesRegisterResult>(
            $"/api/sales/annexure-d?companyId={otherCompanyId}&financialYear={Fy}");
        Assert.Equal(0, otherReg!.GrandTotalQty["pvc_pipe"]);
    }

    [Fact]
    public async Task SalesRegisterWithNoCompanyFilterIncludesEveryInvoiceRegardlessOfSchemeFile()
    {
        var farmerId = await CreateFarmerAsync("Cash Sale Farmer");
        var productId = await FindPvcPipeProductIdAsync();

        // No SchemeFile at all -- same as Python, a non-subsidized/cash
        // sale still counts in the unscoped register.
        var quotationPayload = new QuotationIn(
            SchemeFileId: null, SchemeId: null, FarmerId: farmerId, Date: DateTime.UtcNow.ToString("yyyy-MM-dd"),
            CropId: null, SpacingLabel: null, IrrigationSetType: null, AreaHa: null,
            CgstPct: 0, SgstPct: 0, SubsidyPct: 0, FileExpensePaise: 0, AmountDepositedPaise: 0,
            Items: [new QuotationItemIn(productId, "PVC pipe", 5, "m", 10000)]
        );
        var quotation = (await (await _client.PostAsJsonAsync("/api/quotations", quotationPayload))
            .Content.ReadFromJsonAsync<QuotationOut>())!;
        await _client.PostAsync($"/api/quotations/{quotation.Id}/convert-to-invoice", null);

        var reg = await _client.GetFromJsonAsync<SalesLedger.SalesRegisterResult>($"/api/sales/annexure-d?financialYear={Fy}");
        Assert.Equal(5, reg!.GrandTotalQty["pvc_pipe"]);

        var thisMonth = reg.Months.Single(m => m.Month == DateTime.UtcNow.Month);
        Assert.Equal("Non-subsidized / cash sale", thisMonth.Rows.Single(r => r.FarmerName == "Cash Sale Farmer").SchemeNameEn);
    }

    [Fact]
    public async Task StockBookBalanceIsOpeningPlusPurchasesMinusSales()
    {
        var farmerId = await CreateFarmerAsync("Stock Book Test Farmer");
        var supplierId = (await (await _client.PostAsJsonAsync("/api/suppliers", new SupplierIn("Stock Book Test Supplier", null, null, null, null, null)))
            .Content.ReadFromJsonAsync<SupplierOut>())!.Id;
        var companyId = await CreateCompanyAsync("Stock Book Test Co");
        var schemeFileId = await CreatePocraSchemeFileAsync(farmerId, companyId);
        var productId = await FindPvcPipeProductIdAsync();

        await _client.PutAsJsonAsync("/api/purchases/opening-balance",
            new OpeningBalancesIn(companyId, Fy, new Dictionary<string, double> { ["pvc_pipe"] = 100 }));
        await _client.PostAsJsonAsync("/api/purchases",
            new PurchaseIn(supplierId, companyId, "SB-1", DateTime.UtcNow.ToString("yyyy-MM-dd"), Fy, new() { ["pvc_pipe"] = 40 }));

        await CreateInvoiceAsync(farmerId, schemeFileId, productId, 30, 10000);

        var book = await _client.GetFromJsonAsync<SalesLedger.StockBookResult>($"/api/stock/book?companyId={companyId}&financialYear={Fy}");
        Assert.Equal(100, book!.OpeningBalances["pvc_pipe"]);
        // 100 opening + 40 purchased - 30 sold = 110.
        Assert.Equal(110, book.ClosingBalances["pvc_pipe"]);
        Assert.Single(book.PurchaseBills);
        Assert.Single(book.SalesBills);
    }

    [Fact]
    public async Task AnnexureDPdfReturnsARealTwelveMonthPdf()
    {
        var farmerId = await CreateFarmerAsync("Sales Register PDF Farmer");
        var companyId = await CreateCompanyAsync("Sales Register PDF Co");
        var schemeFileId = await CreatePocraSchemeFileAsync(farmerId, companyId);
        var productId = await FindPvcPipeProductIdAsync();
        await CreateInvoiceAsync(farmerId, schemeFileId, productId, 25, 10000);

        var response = await _client.GetAsync($"/api/sales/annexure-d/pdf?companyId={companyId}&financialYear={Fy}");
        response.EnsureSuccessStatusCode();
        Assert.Equal("application/pdf", response.Content.Headers.ContentType!.MediaType);

        var bytes = await response.Content.ReadAsByteArrayAsync();
        Assert.True(bytes.Length > 2000, "12 month-pages should produce a substantial PDF");
        Assert.Equal("%PDF-", System.Text.Encoding.ASCII.GetString(bytes, 0, 5));
    }

    [Fact]
    public async Task StockBookPdfReturnsARealPdf()
    {
        var companyId = await CreateCompanyAsync("Stock Book PDF Co");

        var response = await _client.GetAsync($"/api/stock/book/pdf?companyId={companyId}&financialYear={Fy}");
        response.EnsureSuccessStatusCode();
        Assert.Equal("application/pdf", response.Content.Headers.ContentType!.MediaType);

        var bytes = await response.Content.ReadAsByteArrayAsync();
        Assert.True(bytes.Length > 500);
        Assert.Equal("%PDF-", System.Text.Encoding.ASCII.GetString(bytes, 0, 5));
    }
}
