import java.io.*;
public class PyroBridge {
 static Class<?> model,in;
 static Object load(String name)throws Exception{
  Object m=model.getConstructor().newInstance();
  if(name.toLowerCase().endsWith(".fds")){
   if(!Boolean.TRUE.equals(model.getMethod("readFDS6File",String.class,boolean.class).invoke(m,new File(name).getAbsolutePath(),false)))throw new IOException("FDS import failed");
  }else try(ObjectInputStream src=(ObjectInputStream)in.getConstructor(InputStream.class,boolean.class).newInstance(new FileInputStream(name),false)){
   model.getMethod("openModel",in,boolean.class).invoke(m,src,false);
  }
  return m;
 }
 public static void main(String[] args){
  try{
   Class.forName("pyrosim.PyroSim").getMethod("initSharedTestInstance").invoke(null);
   model=Class.forName("pyrosim.PyroMod");
   in=Class.forName("pyrosim.io.PyroSimObjectInputStream");
   Object m=load(args[0]);
   if((boolean)model.getMethod("isWriteProtected").invoke(m))throw new IOException("Protected model");
   Object sp=model.getMethod("getSimParams").invoke(m);
   if(args.length>2)sp.getClass().getMethod("setJobTitle",String.class).invoke(sp,args[2]);
   try(ObjectOutputStream out=(ObjectOutputStream)Class.forName("pyrosim.io.PyroSimObjectOutputStream").getConstructor(OutputStream.class).newInstance(new FileOutputStream(args[1]+".psm"))){
    model.getMethod("saveModel",ObjectOutputStream.class).invoke(m,out);
   }
   Object copy=load(args[1]+".psm");
   Class<?> props=Class.forName("pyrosim.io.fds.FDSRenderProps"),origin=Class.forName("pyrosim.io.fds.FDSRenderer$RENDER_ORIGIN"),renderer=Class.forName("pyrosim.io.fds.v6.renderers.FDS6Renderer");
   Object r=renderer.getConstructor(model,props,origin).newInstance(copy,props.getConstructor().newInstance(),origin.getField("DEFAULT").get(null));
   renderer.getMethod("renderFile",File.class).invoke(r,new File(args[1]+".fds").getAbsoluteFile());
   System.out.println("ROUNDTRIP_OK");
   System.exit(0);
  }catch(Throwable e){e.printStackTrace();System.exit(1);}
 }
}



