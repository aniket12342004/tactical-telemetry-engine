import java.util.HexFormat;

public class Main {
    public static void main(String[] args) throws Exception {
        int port = 5001;
        GroundStationServer server = new GroundStationServer(port);
        server.start();
    }
}