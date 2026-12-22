import org.gradle.api.tasks.compile.JavaCompile

plugins {
    id("otel-conformance.java-conventions")
    `java-library`
}

dependencies {
    api(libs.thrift)
    compileOnly(libs.slf4j.api)
    implementation(project(":scenario-support"))
}

val thriftFile = layout.projectDirectory.file("src/main/thrift/echo.thrift")
val generatedThriftDir = layout.buildDirectory.dir("generated/thrift/main")
// The published compiler image stops at 0.22.0; its output compiles against libthrift 0.25.0.
val thriftCompilerVersion = "0.22.0"
val thriftGenerator = "java:generated_annotations=suppress"
val dockerUser =
    providers.provider {
        val uid =
            providers
                .exec { commandLine("id", "-u") }
                .standardOutput.asText
                .get()
                .trim()
        val gid =
            providers
                .exec { commandLine("id", "-g") }
                .standardOutput.asText
                .get()
                .trim()
        "$uid:$gid"
    }

val generateThriftSources =
    tasks.register<Exec>("generateThriftSources") {
        inputs.file(thriftFile)
        inputs.property("thriftCompilerVersion", thriftCompilerVersion)
        inputs.property("thriftGenerator", thriftGenerator)
        outputs.dir(generatedThriftDir)

        executable = "docker"
        args("run", "--rm", "--platform=linux/amd64")
        if (!providers.systemProperty("os.name").get().startsWith("Windows", ignoreCase = true)) {
            inputs.property("dockerUser", dockerUser)
            args("--user", dockerUser.get())
        }
        args(
            "-v",
            "${thriftFile.asFile.absolutePath}:/thrift/input/echo.thrift:ro",
            "-v",
            "${generatedThriftDir.get().asFile.absolutePath}:/thrift/output",
            "ghcr.io/reddit/thrift-compiler:$thriftCompilerVersion",
            "--gen",
            thriftGenerator,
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
