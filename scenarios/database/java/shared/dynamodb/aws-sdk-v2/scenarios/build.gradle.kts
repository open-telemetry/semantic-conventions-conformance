plugins {
    id("otel-conformance.java-conventions")
    `java-library`
}

dependencies {
    implementation(libs.aws.dynamodb)
}
