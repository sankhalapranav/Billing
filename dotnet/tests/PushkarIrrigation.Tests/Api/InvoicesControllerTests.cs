using System.Net.Http.Json;
using PushkarIrrigation.Api.Dtos;
using Xunit;

namespace PushkarIrrigation.Tests.Api;

/// <summary>
/// Port of the router-level convert-to-invoice case in
/// backend/app/routers/quotations.py, plus TaxInvoiceDocument's own
/// QuestPDF pipeline -- proven end to end by actually generating a PDF
/// and checking its bytes are a real PDF (the %PDF magic header), not
/// just that the endpoint returns 200. StockMovement
/// (post_invoice_stock_out in the Python original) isn't ported -- see
/// PORT_STATUS.md.
/// </summary>
public class InvoicesControllerTests : IDisposable
{
    private readonly TestApiFactory _factory = new();
    private readonly HttpClient _client;

    public InvoicesControllerTests()
    {
        _client = _factory.CreateClient();
    }

    public void Dispose() => _factory.Dispose();

    private async Task<FarmerOut> CreateFarmerAsync(string name, string mobile)
    {
        var response = await _client.PostAsJsonAsync("/api/farmers", new FarmerIn(name, mobile, null, null, null));
        response.EnsureSuccessStatusCode();
        return (await response.Content.ReadFromJsonAsync<FarmerOut>())!;
    }

    private async Task<QuotationOut> CreateQuotationAsync(int farmerId)
    {
        var payload = new QuotationIn(
            null, null, farmerId, "2026-09-20", null, null, null, null,
            CgstPct: 2.5, SgstPct: 2.5, SubsidyPct: 0, FileExpensePaise: 0, AmountDepositedPaise: 0,
            Items: [new QuotationItemIn(null, "Drip line", 10, "m", 5000)]
        );
        var response = await _client.PostAsJsonAsync("/api/quotations", payload);
        response.EnsureSuccessStatusCode();
        return (await response.Content.ReadFromJsonAsync<QuotationOut>())!;
    }

    [Fact]
    public async Task ConvertToInvoiceCopiesQuotationTotalsAndItems()
    {
        var farmer = await CreateFarmerAsync("Invoice Test Farmer", "9888800091");
        var quote = await CreateQuotationAsync(farmer.Id);

        // subtotal 10 * 5000 = 50000; +2.5%+2.5% = 52500
        Assert.Equal(52500, quote.GrandTotalPaise);

        var convertResponse = await _client.PostAsync($"/api/quotations/{quote.Id}/convert-to-invoice", null);
        convertResponse.EnsureSuccessStatusCode();
        var invoice = (await convertResponse.Content.ReadFromJsonAsync<InvoiceOut>())!;

        Assert.Equal(quote.Id, invoice.QuotationId);
        Assert.Equal(farmer.Id, invoice.FarmerId);
        Assert.Equal(52500, invoice.TotalPaise);
        Assert.Equal(52500, invoice.BalancePaise);
        Assert.Equal(0, invoice.PaidPaise);
        Assert.Equal("unpaid", invoice.Status);
        Assert.Single(invoice.Items);
        Assert.Equal("Drip line", invoice.Items[0].Description);
        Assert.Equal(50000, invoice.Items[0].AmountPaise);

        // Same "{prefix}/{fy}/{seq:0000}" numbering format as quotations.
        Assert.Matches(@"^[A-Za-z]+/\d{4}-\d{2}/\d{4}$", invoice.InvoiceNumber);

        var fetched = await _client.GetFromJsonAsync<InvoiceOut>($"/api/invoices/{invoice.Id}");
        Assert.Equal(invoice.InvoiceNumber, fetched!.InvoiceNumber);
    }

    [Fact]
    public async Task ConvertToInvoiceMarksTheQuotationBilled()
    {
        var farmer = await CreateFarmerAsync("Billed Status Farmer", "9888800090");
        var quote = await CreateQuotationAsync(farmer.Id);

        await _client.PostAsync($"/api/quotations/{quote.Id}/convert-to-invoice", null);

        var refetched = await _client.GetFromJsonAsync<QuotationOut>($"/api/quotations/{quote.Id}");
        Assert.Equal("billed", refetched!.Status);
    }

    [Fact]
    public async Task InvoiceListSearchFindsByInvoiceNumberAndFarmerName()
    {
        var farmer = await CreateFarmerAsync("Searchable Invoice Farmer", "9888800089");
        var quote = await CreateQuotationAsync(farmer.Id);
        var invoice = (await (await _client.PostAsync($"/api/quotations/{quote.Id}/convert-to-invoice", null))
            .Content.ReadFromJsonAsync<InvoiceOut>())!;

        var byName = await _client.GetFromJsonAsync<List<InvoiceOut>>("/api/invoices?search=Searchable Invoice Farmer");
        Assert.Contains(byName!, i => i.Id == invoice.Id);

        var byNumber = await _client.GetFromJsonAsync<List<InvoiceOut>>($"/api/invoices?search={invoice.InvoiceNumber}");
        Assert.Contains(byNumber!, i => i.Id == invoice.Id);
    }

    [Fact]
    public async Task TaxInvoicePdfGeneratesARealPdf()
    {
        var farmer = await CreateFarmerAsync("PDF Test Farmer", "9888800088");
        var quote = await CreateQuotationAsync(farmer.Id);
        var invoice = (await (await _client.PostAsync($"/api/quotations/{quote.Id}/convert-to-invoice", null))
            .Content.ReadFromJsonAsync<InvoiceOut>())!;

        var response = await _client.GetAsync($"/api/invoices/{invoice.Id}/tax-invoice.pdf");
        response.EnsureSuccessStatusCode();
        Assert.Equal("application/pdf", response.Content.Headers.ContentType!.MediaType);

        var bytes = await response.Content.ReadAsByteArrayAsync();
        Assert.True(bytes.Length > 500, "PDF should be a real, non-trivial document, not an empty stub");
        // Every valid PDF starts with this magic header -- proves QuestPDF
        // actually rendered a real PDF, not just that the endpoint returned 200.
        Assert.Equal("%PDF-", System.Text.Encoding.ASCII.GetString(bytes, 0, 5));
    }

    [Fact]
    public async Task TaxInvoicePdfForUnknownInvoiceReturns404()
    {
        var response = await _client.GetAsync("/api/invoices/999999/tax-invoice.pdf");
        Assert.Equal(System.Net.HttpStatusCode.NotFound, response.StatusCode);
    }

    private async Task<InvoiceOut> CreateInvoiceAsync(string farmerName, string mobile)
    {
        var farmer = await CreateFarmerAsync(farmerName, mobile);
        var quote = await CreateQuotationAsync(farmer.Id);
        var response = await _client.PostAsync($"/api/quotations/{quote.Id}/convert-to-invoice", null);
        return (await response.Content.ReadFromJsonAsync<InvoiceOut>())!;
    }

    [Fact]
    public async Task RecordPaymentReducesBalanceAndMovesStatusToPartial()
    {
        var invoice = await CreateInvoiceAsync("Payment Test Farmer", "9888800087");

        var response = await _client.PostAsJsonAsync($"/api/invoices/{invoice.Id}/payments?userName=shop-owner",
            new PaymentIn(20000, "Cash", null, "First instalment"));
        response.EnsureSuccessStatusCode();
        var updated = (await response.Content.ReadFromJsonAsync<InvoiceOut>())!;

        Assert.Equal(20000, updated.PaidPaise);
        Assert.Equal(invoice.TotalPaise - 20000, updated.BalancePaise);
        Assert.Equal("partial", updated.Status);

        var payments = await _client.GetFromJsonAsync<List<PaymentOut>>($"/api/invoices/{invoice.Id}/payments");
        Assert.Single(payments!);
        Assert.Equal(20000, payments![0].AmountPaise);
        Assert.Equal("shop-owner", payments[0].RecordedBy);
    }

    [Fact]
    public async Task RecordPaymentForTheFullBalanceMarksTheInvoicePaid()
    {
        var invoice = await CreateInvoiceAsync("Full Payment Farmer", "9888800086");

        var response = await _client.PostAsJsonAsync($"/api/invoices/{invoice.Id}/payments",
            new PaymentIn(invoice.TotalPaise, "Bank Transfer", null, null));
        response.EnsureSuccessStatusCode();
        var updated = (await response.Content.ReadFromJsonAsync<InvoiceOut>())!;

        Assert.Equal(0, updated.BalancePaise);
        Assert.Equal("paid", updated.Status);
    }

    [Fact]
    public async Task RecordPaymentExceedingTheBalanceReturnsBadRequest()
    {
        var invoice = await CreateInvoiceAsync("Overpay Test Farmer", "9888800085");

        var response = await _client.PostAsJsonAsync($"/api/invoices/{invoice.Id}/payments",
            new PaymentIn(invoice.TotalPaise + 100, "Cash", null, null));
        Assert.Equal(System.Net.HttpStatusCode.BadRequest, response.StatusCode);
    }

    [Fact]
    public async Task RecordPaymentForAnUnknownInvoiceReturns404()
    {
        var response = await _client.PostAsJsonAsync("/api/invoices/999999/payments", new PaymentIn(100, "Cash", null, null));
        Assert.Equal(System.Net.HttpStatusCode.NotFound, response.StatusCode);
    }
}
