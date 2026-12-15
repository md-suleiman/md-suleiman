import { storage } from '../lib/shared.mjs'
import { reader } from '../lib/serve.mjs'

export const config = {
  path:['/','/profile.json','/status.json','/stats/*','/galaxy/*','/pacman/*'],
  method:['GET','HEAD']
}

const serve = reader(storage)
export default async function handler(req, context) {
  return serve(req, context)
}
