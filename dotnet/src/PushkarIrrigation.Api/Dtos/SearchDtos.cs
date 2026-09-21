namespace PushkarIrrigation.Api.Dtos;

/// <summary>The customer's own full-architecture spec's global search
/// (farmer/mobile/application/gat/shivar/quotation/order/delivery-
/// challan/invoice/batch/CML/serial) -- see GlobalSearchLedger's own
/// doc comment. Every list reuses an existing lightweight summary DTO
/// where one already exists (Wave O's FarmerProfileDtos, Wave N's
/// ProductSerialOut) rather than inventing a parallel shape.</summary>
public record SearchResultsOut(
    List<FarmerOut> Farmers,
    List<LandSummaryOut> Lands,
    List<SchemeFileSummaryOut> SchemeFiles,
    List<QuotationSummaryOut> Quotations,
    List<OrderSummaryOut> Orders,
    List<DeliveryChallanSummaryOut> DeliveryChallans,
    List<InvoiceSummaryOut> Invoices,
    List<string> Batches,
    List<ManufacturingCompanyOut> CmlCompanies,
    List<ProductSerialOut> Serials
);
