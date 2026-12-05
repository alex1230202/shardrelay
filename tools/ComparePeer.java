import com.backblaze.erasure.ReedSolomon;
import java.io.*;

public class ComparePeer {
    public static void main(String[] args) throws IOException {
        try (var in = new DataInputStream(new BufferedInputStream(new FileInputStream(args[0])));
             var out = new DataOutputStream(new BufferedOutputStream(new FileOutputStream(args[1])))) {
            int cases = in.readInt();
            for (int item=0; item<cases; item++) {
                int k=in.readUnsignedByte(), m=in.readUnsignedByte(), n=in.readUnsignedShort();
                byte[][] shards=new byte[k+m][n];
                for (int j=0;j<k;j++) in.readFully(shards[j]);
                ReedSolomon rs=ReedSolomon.create(k,m);
                rs.encodeParity(shards,0,n);
                for (int j=k;j<k+m;j++) out.write(shards[j]);
                boolean[] have=new boolean[k+m];
                for (int j=0;j<k+m;j++) {
                    have[j]=in.readUnsignedByte()==1;
                    if (!have[j]) shards[j]=new byte[n];
                }
                rs.decodeMissing(shards,have,0,n);
                for (int j=0;j<k;j++) out.write(shards[j]);
            }
            if (in.read()!=-1) throw new IOException("trailing input");
        }
    }
}
