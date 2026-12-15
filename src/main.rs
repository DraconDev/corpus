#[tokio::main]
async fn main() {
    corpus::server::run_cli().await;
}
