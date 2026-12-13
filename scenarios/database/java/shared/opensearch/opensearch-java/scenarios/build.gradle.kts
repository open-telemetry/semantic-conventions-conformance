plugins {
    id("otel-conformance.java-conventions")
    `java-library`
}

dependencies {
    implementation(project(":scenario-support"))
    implementation(libs.opensearch.java)
    implementation(libs.jackson.databind)
    implementation(libs.reactivestreams)
}
