namespace PushkarIrrigation.Api.Dtos;

public record LoginIn(string Username, string Password);

public record ChangePasswordIn(string CurrentPassword, string NewPassword);

public record UserOut(int Id, string Username, string Name, string Role, bool IsActive);

public record MeOut(int Id, string Username, string Name, string Role, bool IsActive, bool HasDefaultPassword);

public record UserCreateIn(string Username, string Name, string Password, string Role = "operator");

public record UserRegisterIn(string Username, string Name, string Password);
