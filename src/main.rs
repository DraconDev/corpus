use std::process::Command;

fn main() {
    let status = Command::new("./run.sh")
        .status()
        .expect("failed to start Corpus through ./run.sh");

    std::process::exit(status.code().unwrap_or(1));
}
