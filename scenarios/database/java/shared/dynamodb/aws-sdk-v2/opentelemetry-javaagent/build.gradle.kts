plugins {
    id("otel-conformance.scenario-launcher")
}

dependencies {
    implementation(project(":shared:dynamodb:aws-sdk-v2:scenarios"))
    implementation(project(":scenario-support"))
    add("javaAgent", libs.opentelemetry.javaagent)
}
