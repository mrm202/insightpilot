import { NextResponse } from "next/server";
import { v2 as cloudinary } from "cloudinary";
export const runtime = "nodejs";

// export async function POST(req) {
//   console.log("FULL ENV DUMP:");
//   console.log(JSON.stringify(process.env, null, 2));

//   return new Response("ok");
// }


cloudinary.config({
    cloud_name: process.env.CLOUDINARY_CLOUD_NAME,
    api_key: process.env.CLOUDINARY_API_KEY,
    api_secret: process.env.CLOUDINARY_API_SECRET,
});

export async function POST(req) {
    
    try {
        // console.log("Runtime cloud name:", process.env.CLOUDINARY_CLOUD_NAME);
        const body = await req.json();
        const { publicId } = body;
        const timestamp = Math.round(Date.now() / 1000);

        const paramsToSign = {
            timestamp: timestamp,
            folder: "uploads",
            public_id: publicId,
            use_filename: true,
            unique_filename: false,
        };

        const signature = cloudinary.utils.api_sign_request(
            paramsToSign,
            process.env.CLOUDINARY_API_SECRET
        );

        return NextResponse.json({
            timestamp,
            signature,
            cloudName: process.env.CLOUDINARY_CLOUD_NAME,
            apiKey: process.env.CLOUDINARY_API_KEY,
            folder: "uploads",
        });
    } catch (error) {
        console.error(error);
        return NextResponse.json(
            { message: "Failed to generate signature" },
            { status: 500 }
        );
    }
}