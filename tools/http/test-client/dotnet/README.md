# .NET HTTP test client

The .NET helper for the shared HTTP [contract](../contract.yaml).
`HttpContract` reads the version embedded at build time. After changing the
contract, rebuild before testing with `--no-build`, or republish before
reusing a scenario runtime.

`HttpServerWorkload.Respond` looks up answers for server scenarios. To send the
runner-selected request, pass an asynchronous `HttpClientWorkload.Sender`
returning `Task<HttpContract.Response>` to `HttpClientWorkload.DriveAsync`.
This project's unit tests exercise both helpers together.
