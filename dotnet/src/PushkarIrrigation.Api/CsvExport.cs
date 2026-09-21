using System.Globalization;
using System.Reflection;
using System.Text;

namespace PushkarIrrigation.Api;

/// <summary>
/// Port of app/routers/reports.py's own `_csv_response` -- a plain,
/// dependency-free CSV writer (Python's uses stdlib `csv`, this uses
/// reflection over a record's own public properties for the header row
/// rather than pulling in a CSV package for six report types). RFC
/// 4180 quoting: a field is quoted only when it needs to be (contains a
/// comma, quote, or newline), quotes inside a quoted field are doubled.
/// </summary>
public static class CsvExport
{
    public static string Render<T>(IEnumerable<T> rows)
    {
        var properties = typeof(T).GetProperties(BindingFlags.Public | BindingFlags.Instance);
        var sb = new StringBuilder();

        sb.AppendLine(string.Join(',', properties.Select(p => Escape(p.Name))));
        foreach (var row in rows)
        {
            var values = properties.Select(p => Escape(FormatValue(p.GetValue(row))));
            sb.AppendLine(string.Join(',', values));
        }
        return sb.ToString();
    }

    private static string FormatValue(object? value) => value switch
    {
        null => "",
        decimal d => d.ToString(CultureInfo.InvariantCulture),
        double d => d.ToString(CultureInfo.InvariantCulture),
        _ => value.ToString() ?? "",
    };

    private static string Escape(string value)
    {
        if (value.IndexOfAny([',', '"', '\n', '\r']) < 0) return value;
        return $"\"{value.Replace("\"", "\"\"")}\"";
    }
}
