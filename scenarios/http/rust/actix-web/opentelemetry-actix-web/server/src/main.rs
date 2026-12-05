// Copyright The OpenTelemetry Authors
// SPDX-License-Identifier: Apache-2.0

use std::error::Error;
use std::io;

use actix_web::dev::Server;
use actix_web::{App, HttpServer};
use opentelemetry_instrumentation_actix_web::{RequestMetrics, RequestTracing};
use otel_conformance_scenario_sdk::ScenarioSdk;
use tokio::sync::oneshot;

type BoxError = Box<dyn Error>;

#[actix_web::main]
async fn main() -> Result<(), BoxError> {
    let sdk = ScenarioSdk::initialize()?;
    let result = run().await;
    let shutdown = actix_web::rt::task::spawn_blocking(move || sdk.shutdown()).await;
    result?;
    shutdown??;
    Ok(())
}

async fn run() -> Result<(), BoxError> {
    let port = otel_conformance_http::scenario_port()?;
    let server = HttpServer::new(|| {
        App::new()
            .wrap(RequestTracing::new())
            .wrap(RequestMetrics::default())
            .configure(actix_web_scenarios::configure)
    })
    .bind(("127.0.0.1", port))?
    .run();

    let (sender, eof) = oneshot::channel();
    // Stdin can stay open after the server stops; the runtime must not join this thread.
    let _stdin = std::thread::Builder::new()
        .name("scenario-stdin".to_owned())
        .spawn(move || {
            let _ = sender.send(otel_conformance_scenario::wait_for_eof());
        })?;
    serve(server, eof).await
}

async fn serve(server: Server, eof: oneshot::Receiver<io::Result<()>>) -> Result<(), BoxError> {
    let handle = server.handle();
    let mut server_task = actix_web::rt::spawn(server);

    tokio::select! {
        result = &mut server_task => {
            result??;
            Err(io::Error::other("Actix server stopped before stdin closed").into())
        }
        result = eof => {
            handle.stop(true).await;
            server_task.await??;
            result??;
            Ok(())
        }
    }
}

#[cfg(test)]
mod tests {
    use std::time::Duration;

    use super::{oneshot, serve, App, HttpServer};

    #[actix_web::test]
    async fn early_server_exit_is_reported_while_stdin_stays_open() {
        let server = HttpServer::new(App::new)
            .workers(1)
            .bind(("127.0.0.1", 0))
            .expect("bind an ephemeral port")
            .run();
        let handle = server.handle();
        let (_sender, eof) = oneshot::channel();

        let (result, ()) = actix_web::rt::time::timeout(Duration::from_secs(5), async {
            tokio::join!(serve(server, eof), handle.stop(false))
        })
        .await
        .expect("an early server stop should not wait for stdin");
        assert_eq!(
            result.expect_err("the server stopped early").to_string(),
            "Actix server stopped before stdin closed"
        );
    }
}
