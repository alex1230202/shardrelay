import java.nio.file.*;
import java.util.*;
import java.util.stream.*;
import javax.tools.ToolProvider;

class CompileReference {
    public static void main(String[] args) throws Exception {
        if (args.length != 3) throw new IllegalArgumentException("UPSTREAM_JAVA BRIDGE_JAVA CLASSES");
        ArrayList<String> files = new ArrayList<>();
        files.add("-d");
        files.add(args[2]);
        try (Stream<Path> paths = Files.walk(Path.of(args[0]))) {
            paths.filter(p -> p.toString().endsWith(".java")).sorted().forEach(p -> files.add(p.toString()));
        }
        files.add(args[1]);
        var compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) throw new IllegalStateException("a Java compiler is required");
        System.exit(compiler.run(null, System.out, System.err, files.toArray(String[]::new)));
    }
}
