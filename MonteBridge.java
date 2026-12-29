public class MonteBridge {
 public static void main(String[] args) throws Exception {
   Class.forName("inferno.TestSim").getConstructor(String[].class).newInstance((Object)new String[0]);
   Class.forName("montecarlo.Run").getMethod("main",String[].class).invoke(null,(Object)args);
   System.exit(0);
 }
}
