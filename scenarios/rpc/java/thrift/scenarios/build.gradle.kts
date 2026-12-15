import org.gradle.api.tasks.compile.JavaCompile

plugins {
    id("otel-conformance.java-conventions")
    `java-library`
}

dependencies {
    api(libs.thrift)
    implementation(project(":scenario-support"))
}

val thriftFile = layout.projectDirectory.file("src/main/thrift/echo.thrift")
val generatedThriftDir = layout.buildDirectory.dir("generated/thrift/main")

val generateThriftSources =
    tasks.register<Exec>("generateThriftSources") {
        inputs.file(thriftFile)
        outputs.dir(generatedThriftDir)

        executable = "docker"
        args(
            "run",
            "--rm",
            "--platform=linux/amd64",
            "-v",
            "${thriftFile.asFile.absolutePath}:/thrift/input/echo.thrift:ro",
            "-v",
            "${generatedThriftDir.get().asFile.absolutePath}:/thrift/output",
            "ghcr.io/reddit/thrift-compiler:0.13.0",
            "--gen",
            "java",
            "-out",
            "/thrift/output",
            "/thrift/input/echo.thrift",
        )
        doFirst {
            generatedThriftDir.get().asFile.mkdirs()
        }
    }

sourceSets.main {
    java.srcDir(generatedThriftDir)
}

tasks.named<JavaCompile>("compileJava") {
    dependsOn(generateThriftSources)
    options.compilerArgs.add("-Xlint:-dangling-doc-comments")
}
